/**
 * Paced Adaptive Orchestrator (`paced-orchestrator.ts`)
 *
 * Portable Pi >=1.11 extension providing `<provider>/paced` (default `nemochonk/paced`,
 * override via `NEMOCHONK_PROVIDER`):
 * 1. Bounded Same-Weights Adaptive Effort:
 *    - Routes Prompt 1 (`initial_planning`, or `<16K`-token follow-ups, or `--thinking max`)
 *      and `<=2` recoverable tool-error step-ups per user prompt to `nemochonk-deep`
 *      (`max` with an 8,192-token thinking cap), and routine inner-loop continuations
 *      plus warm `>=16K`-token follow-ups to `nemochonk-fast` (`low`).
 *    - Preserves `reasoning_content` across `nemochonk-deep <-> nemochonk-fast` switches
 *      (Pi's stock `transformMessages` strips thinking whenever `assistant.model !== model.id`)
 *      and avoids Tekken v15 head-of-prompt `[MODEL_SETTINGS]` KV cache invalidation on warm threads.
 * 2. Run-Budget & Anti-Spiral Pacing (0 LLM tokens):
 *    - `PI_RUN_BUDGET_SEC` activates 40% exploration-to-write and 72% wrap-up notices.
 *    - Unbounded sessions nudge once after >=12 turns and >=24 tool calls with 0 edits.
 * 3. Out-of-Band Pre-Settle Gate (`agent_before_settle`, ~2.5s):
 *    - On multi-step runs (>=4 turns and >=6 tool calls), runs one out-of-band `nemochonk-fast`
 *      (`cacheRetention: "none"`) completeness check (`0` worker context tokens when `ON_TRACK`).
 */

import * as fs from "node:fs";
import * as path from "node:path";
import { uuidv7 } from "@earendil-works/pi-ai";
import type { Message } from "@earendil-works/pi-ai";
import type { ExtensionAPI, ModelRouteRequest } from "@earendil-works/pi-coding-agent";

const PROVIDER_ID = (process.env.NEMOCHONK_PROVIDER || "nemochonk").trim();
const FAST_MODEL_ID = (process.env.NEMOCHONK_FAST_MODEL || "nemochonk-fast").trim();
const DEEP_MODEL_ID = (process.env.NEMOCHONK_DEEP_MODEL || "nemochonk-deep").trim();

const MAX_DEEP_TURNS_PER_PROMPT = 3;
const DEFAULT_DEEP_BUDGET_TOKENS = 8_192;
const DEFAULT_WARM_CACHE_THRESHOLD_TOKENS = 16_384;
const PACED_TARGET_IDS = new Set([FAST_MODEL_ID, DEEP_MODEL_ID, "coding-fast", "coding-deep"]);
const UNRECOVERABLE_TOOL_ERROR_SUBSTRINGS = [
	"is not available",
	"unknown tool",
	"tool not found",
	"not in the available tools",
	"blocked: pi oauth",
	"harmony recipient/template syntax",
	"stopped repeated harmony-syntax",
];

interface PacedState {
	turnCount: number;
	deepTurnsUsed: number;
}

interface TurnDigest {
	turn: number;
	tools: string[];
	errors: string[];
}

interface PlainAssistantThinking {
	textHead: string;
	thinking: string;
}

function parsePositiveIntEnv(name: string, fallback: number): number {
	const raw = (process.env[name] || "").trim();
	if (!raw) return fallback;
	const val = Number(raw);
	return Number.isFinite(val) && val > 0 ? Math.floor(val) : fallback;
}

function parseBudgetSec(): number {
	const raw = (process.env.PI_RUN_BUDGET_SEC || "").trim();
	if (!raw) return 0;
	const val = Number(raw);
	return Number.isFinite(val) && val > 0 ? val : 0;
}

function logJsonl(filename: string, entry: Record<string, unknown>): void {
	const logDir = (process.env.PI_ORCHESTRATOR_LOG_DIR || "").trim();
	if (!logDir) return;
	try {
		fs.mkdirSync(logDir, { recursive: true });
		fs.appendFileSync(path.join(logDir, filename), JSON.stringify({ ts: Date.now() / 1000, ...entry }) + "\n");
	} catch {
		// ignore optional telemetry write errors
	}
}

function extractText(content: unknown): string {
	if (typeof content === "string") return content;
	if (!Array.isArray(content)) return "";
	return content
		.map((b) =>
			b && typeof b === "object" && (b as { type?: string }).type === "text"
				? String((b as { text?: string }).text ?? "")
				: "",
		)
		.filter(Boolean)
		.join("\n");
}

function normalizeCallIdKey(id: string): string {
	if (!id.includes("|")) return id;
	const sep = id.indexOf("|");
	const callId = id.slice(0, sep).replace(/[^a-zA-Z0-9_-]/g, "_");
	const itemId = id.slice(sep + 1).replace(/[^a-zA-Z0-9_-]/g, "_");
	const combined = itemId.length > 0 ? `${callId}_${itemId}` : callId;
	return combined.length <= 40 ? combined : combined.slice(0, 40);
}

function isUnrecoverableToolErrorText(text: string): boolean {
	const lower = text.toLowerCase();
	return UNRECOVERABLE_TOOL_ERROR_SUBSTRINGS.some((needle) => lower.includes(needle));
}

function hadRecentToolError(messages: readonly Message[]): boolean {
	let lastAssistantIdx = -1;
	for (let i = messages.length - 1; i >= 0; i--) {
		if (messages[i]?.role === "assistant") {
			lastAssistantIdx = i;
			break;
		}
	}
	if (lastAssistantIdx < 0) return false;
	for (let i = lastAssistantIdx + 1; i < messages.length; i++) {
		const m = messages[i] as { role?: string; isError?: boolean; content?: unknown };
		if (m.role === "toolResult" && m.isError) {
			const text = extractText(m.content);
			if (text && isUnrecoverableToolErrorText(text)) continue;
			return true;
		}
	}
	return false;
}

export function estimateTranscriptTokens(messages: readonly Message[]): number {
	let chars = 0;
	for (const m of messages) {
		if (!m || typeof m !== "object") continue;
		const content = (m as { content?: unknown }).content;
		if (typeof content === "string") {
			chars += content.length;
			continue;
		}
		if (!Array.isArray(content)) continue;
		for (const part of content) {
			if (!part || typeof part !== "object") continue;
			const p = part as {
				type?: string;
				text?: string;
				thinking?: string;
				name?: string;
				arguments?: unknown;
			};
			if (p.type === "text" && typeof p.text === "string") {
				chars += p.text.length;
			} else if (p.type === "thinking" && typeof p.thinking === "string") {
				chars += p.thinking.length;
			} else if (p.type === "toolCall") {
				chars += (p.name?.length ?? 0) + JSON.stringify(p.arguments ?? {}).length;
			}
		}
	}
	return Math.ceil(chars / 4);
}

export function applyPacedWireFixes(
	payload: Record<string, unknown>,
	isPacedActive: boolean,
	thinkingByToolCallId: ReadonlyMap<string, string>,
	plainAssistantThinking: readonly PlainAssistantThinking[],
	deepBudgetTokens: number = DEFAULT_DEEP_BUDGET_TOKENS,
): Record<string, unknown> {
	const modelId = typeof payload.model === "string" ? payload.model : "";
	if (!PACED_TARGET_IDS.has(modelId)) return payload;

	let nextPayload: Record<string, unknown> | undefined;

	if (isPacedActive && (modelId === DEEP_MODEL_ID || modelId === "coding-deep") && payload.reasoning_budget_tokens === undefined) {
		nextPayload = { ...(nextPayload ?? payload), reasoning_budget_tokens: deepBudgetTokens };
	}

	if (Array.isArray(payload.messages) && (thinkingByToolCallId.size > 0 || plainAssistantThinking.length > 0)) {
		let messagesChanged = false;
		let plainCursor = 0;
		const nextMessages = payload.messages.map((rawMsg) => {
			if (!rawMsg || typeof rawMsg !== "object") return rawMsg;
			const msg = rawMsg as Record<string, unknown>;
			if (msg.role !== "assistant") return rawMsg;

			const existing = msg.reasoning_content;
			const toolCalls = Array.isArray(msg.tool_calls) ? (msg.tool_calls as Array<Record<string, unknown>>) : [];
			if (typeof existing === "string" && existing.length > 0) {
				if (toolCalls.length === 0 && plainCursor < plainAssistantThinking.length) {
					plainCursor += 1;
				}
				return rawMsg;
			}

			let restored: string | undefined;
			for (const tc of toolCalls) {
				const id = typeof tc?.id === "string" ? tc.id : "";
				if (id && thinkingByToolCallId.has(id)) {
					restored = thinkingByToolCallId.get(id);
					break;
				}
			}

			if (!restored && toolCalls.length === 0 && typeof msg.content === "string" && msg.content.length > 0) {
				for (let idx = plainCursor; idx < plainAssistantThinking.length; idx++) {
					const candidate = plainAssistantThinking[idx];
					if (candidate && msg.content.startsWith(candidate.textHead)) {
						restored = candidate.thinking;
						plainCursor = idx + 1;
						break;
					}
				}
			}

			if (!restored) return rawMsg;
			messagesChanged = true;
			return { ...msg, reasoning_content: restored };
		});

		if (messagesChanged) {
			nextPayload = { ...(nextPayload ?? payload), messages: nextMessages };
		}
	}

	return nextPayload ?? payload;
}

export default function (pi: ExtensionAPI) {
	let promptStartMs = Date.now();
	let userGoal = "";
	let turns = 0;
	let totalToolCalls = 0;
	let writeOrEditCount = 0;
	let explorationNudgeSent = false;
	let wrapUpNoticeSent = false;
	let preSettleChecked = false;
	const history: TurnDigest[] = [];
	const thinkingByToolCallId = new Map<string, string>();
	const plainAssistantThinking: PlainAssistantThinking[] = [];

	pi.registerVirtualModel<PacedState>({
		provider: PROVIDER_ID,
		id: "paced",
		name: "Paced Adaptive Orchestrator (Plan High -> Execute Low + Error Step-Up)",
		thinkingLevels: ["low", "high", "max"],
		contextWindow: 262_144,
		maxTokens: 32_768,
		route(request: ModelRouteRequest<PacedState>, ctx) {
			const fast = ctx.modelRegistry.find(PROVIDER_ID, FAST_MODEL_ID);
			const deep = ctx.modelRegistry.find(PROVIDER_ID, DEEP_MODEL_ID) ?? fast;
			if (!fast || !deep) {
				throw new Error(`Model ${PROVIDER_ID}/${FAST_MODEL_ID} not found in Pi model catalog`);
			}

			if (request.reason === "direct") {
				return { model: fast, thinkingLevel: "low" };
			}

			const prev = request.state ?? { turnCount: 0, deepTurnsUsed: 0 };
			const turnCount = prev.turnCount + 1;

			if (request.thinkingLevel === "low") {
				const next: PacedState = {
					turnCount,
					deepTurnsUsed: request.reason === "user" ? 0 : prev.deepTurnsUsed,
				};
				logJsonl("paced-router.jsonl", { turn: turnCount, target: fast.id, level: "low", rule: "pinned_low" });
				return { model: fast, thinkingLevel: "low", state: next };
			}

			if (request.reason === "user") {
				const warmThreshold = parsePositiveIntEnv(
					"PI_PACED_WARM_CACHE_TOKENS",
					DEFAULT_WARM_CACHE_THRESHOLD_TOKENS,
				);
				const estTokens = prev.turnCount > 0 ? estimateTranscriptTokens(request.messages) : 0;
				if (prev.turnCount > 0 && request.thinkingLevel !== "max" && estTokens >= warmThreshold) {
					const next: PacedState = { turnCount, deepTurnsUsed: 0 };
					logJsonl("paced-router.jsonl", {
						turn: turnCount,
						target: fast.id,
						level: "low",
						estTokens,
						rule: "warm_cache_followup",
					});
					return { model: fast, thinkingLevel: "low", state: next };
				}
				const next: PacedState = { turnCount, deepTurnsUsed: 1 };
				logJsonl("paced-router.jsonl", {
					turn: turnCount,
					target: deep.id,
					level: "max",
					estTokens,
					rule: "initial_planning",
				});
				return { model: deep, thinkingLevel: "max", state: next };
			}

			if (
				(request.reason === "retry" || hadRecentToolError(request.messages)) &&
				prev.deepTurnsUsed < MAX_DEEP_TURNS_PER_PROMPT
			) {
				const next: PacedState = { turnCount, deepTurnsUsed: prev.deepTurnsUsed + 1 };
				logJsonl("paced-router.jsonl", {
					turn: turnCount,
					target: deep.id,
					level: "max",
					rule: request.reason === "retry" ? "retry_step_up" : "bounded_error_step_up",
				});
				return { model: deep, thinkingLevel: "max", state: next };
			}

			const next: PacedState = { turnCount, deepTurnsUsed: prev.deepTurnsUsed };
			logJsonl("paced-router.jsonl", { turn: turnCount, target: fast.id, level: "low", rule: "fast_execution" });
			return { model: fast, thinkingLevel: "low", state: next };
		},
	});

	pi.on("context", async (event) => {
		thinkingByToolCallId.clear();
		plainAssistantThinking.length = 0;

		for (const msg of event.messages ?? []) {
			if (!msg || typeof msg !== "object" || msg.role !== "assistant") continue;
			const aMsg = msg as {
				provider?: string;
				model?: string;
				stopReason?: string;
				content?: unknown;
			};
			if (aMsg.provider !== PROVIDER_ID || !PACED_TARGET_IDS.has(String(aMsg.model ?? ""))) continue;
			if (aMsg.stopReason === "error" || aMsg.stopReason === "aborted") continue;
			if (!Array.isArray(aMsg.content)) continue;

			const thinkingParts: string[] = [];
			const toolCallIds: string[] = [];
			const textParts: string[] = [];

			for (const block of aMsg.content) {
				if (!block || typeof block !== "object") continue;
				const b = block as { type?: string; thinking?: string; text?: string; id?: string };
				if (b.type === "thinking" && typeof b.thinking === "string" && b.thinking.trim().length > 0) {
					thinkingParts.push(b.thinking);
				} else if (b.type === "toolCall" && typeof b.id === "string" && b.id.length > 0) {
					toolCallIds.push(b.id);
				} else if (b.type === "text" && typeof b.text === "string" && b.text.trim().length > 0) {
					textParts.push(b.text);
				}
			}

			if (thinkingParts.length === 0) continue;
			const joinedThinking = thinkingParts.join("\n");

			if (toolCallIds.length > 0) {
				for (const id of toolCallIds) {
					thinkingByToolCallId.set(id, joinedThinking);
					thinkingByToolCallId.set(normalizeCallIdKey(id), joinedThinking);
				}
			} else if (textParts.length > 0) {
				plainAssistantThinking.push({
					textHead: textParts.join("").slice(0, 80),
					thinking: joinedThinking,
				});
			}
		}
		return undefined;
	});

	pi.on("before_provider_request", async (event, ctx) => {
		const rawPayload = (event as { payload?: unknown }).payload;
		if (!rawPayload || typeof rawPayload !== "object" || Array.isArray(rawPayload)) {
			return undefined;
		}
		const isPacedActive = ctx.model?.provider === PROVIDER_ID && ctx.model?.id === "paced";
		const deepBudget = parsePositiveIntEnv("PI_PACED_DEEP_BUDGET_TOKENS", DEFAULT_DEEP_BUDGET_TOKENS);
		const updated = applyPacedWireFixes(
			rawPayload as Record<string, unknown>,
			isPacedActive,
			thinkingByToolCallId,
			plainAssistantThinking,
			deepBudget,
		);
		return updated === rawPayload ? undefined : updated;
	});

	pi.on("before_agent_start", async (event) => {
		if (event.messageType === "user" && event.prompt) {
			promptStartMs = Date.now();
			userGoal = event.prompt;
			turns = 0;
			totalToolCalls = 0;
			writeOrEditCount = 0;
			explorationNudgeSent = false;
			wrapUpNoticeSent = false;
			preSettleChecked = false;
			history.length = 0;
		}
	});

	pi.on("turn_end", async (event, ctx) => {
		turns += 1;
		const tools: string[] = [];
		if (Array.isArray(event.message?.content)) {
			for (const part of event.message.content) {
				if (part && typeof part === "object" && (part as { type?: string }).type === "toolCall") {
					const b = part as { name?: string; arguments?: Record<string, unknown> };
					const tName = String(b.name ?? "");
					const argPrev = JSON.stringify(b.arguments ?? {}).slice(0, 120);
					tools.push(`${tName}(${argPrev})`);
					totalToolCalls += 1;
					if (tName === "write" || tName === "edit") {
						writeOrEditCount += 1;
					}
				}
			}
		}
		const errors: string[] = [];
		for (const tr of event.toolResults ?? []) {
			if (tr.isError) {
				errors.push(`${tr.toolName}: ${extractText(tr.content).slice(0, 140)}`);
			}
		}
		history.push({ turn: turns, tools, errors });

		if (event.outcome !== "completed" || (event.toolResults ?? []).length === 0) return;

		const budgetSec = parseBudgetSec();
		const isPacedActive = ctx.model?.provider === PROVIDER_ID && ctx.model?.id === "paced";
		if (!isPacedActive && budgetSec <= 0) return;

		const elapsedSec = (Date.now() - promptStartMs) / 1000;

		if (budgetSec > 0) {
			const frac = elapsedSec / budgetSec;
			if (!wrapUpNoticeSent && frac >= 0.72) {
				wrapUpNoticeSent = true;
				const rem = Math.max(0, Math.round(budgetSec - elapsedSec));
				const msg = `[Run budget notice: ${Math.round(frac * 100)}% elapsed, ~${rem}s remaining] Wrap up now: finish writing all remaining deliverable files and run the required verification/test commands immediately before the session deadline.`;
				logJsonl("paced-supervisor.jsonl", { phase: "budget_wrapup_72pct", turnsObserved: turns, elapsedSec, verdict: "STEER" });
				return {
					entries: [
						...event.entries,
						{ type: "custom_message", customType: "run-budget-wrapup", content: msg, display: true },
					],
					continue: true,
				};
			}

			if (!explorationNudgeSent && writeOrEditCount === 0 && (turns >= 10 || frac >= 0.4)) {
				explorationNudgeSent = true;
				const msg = `[Run budget notice: ${Math.round(frac * 100)}% elapsed across ${turns} exploration turns with 0 file writes] Transition from open-ended exploration to execution: write your completed deliverables from verified evidence and proceed through the remaining implementation and verification steps.`;
				logJsonl("paced-supervisor.jsonl", { phase: "exploration_transition_40pct", turnsObserved: turns, elapsedSec, verdict: "STEER" });
				return {
					entries: [
						...event.entries,
						{ type: "custom_message", customType: "run-budget-transition", content: msg, display: true },
					],
					continue: true,
				};
			}
			return;
		}

		if (!explorationNudgeSent && writeOrEditCount === 0 && turns >= 12 && totalToolCalls >= 24) {
			explorationNudgeSent = true;
			const msg = `[Exploration checkpoint: ${turns} turns / ${totalToolCalls} tool calls without file edits] If this is a read-only investigation, synthesize your findings now; if it requires file outputs or edits, transition from exploration to execution.`;
			logJsonl("paced-supervisor.jsonl", { phase: "unbounded_exploration_checkpoint", turnsObserved: turns, elapsedSec, verdict: "STEER" });
			return {
				entries: [
					...event.entries,
					{ type: "custom_message", customType: "exploration-checkpoint", content: msg, display: true },
				],
				continue: true,
			};
		}
	});

	pi.on("agent_before_settle", async (event, ctx) => {
		if (preSettleChecked || !userGoal || turns < 4 || totalToolCalls < 6) return;
		const budgetSec = parseBudgetSec();
		const isPacedActive = ctx.model?.provider === PROVIDER_ID && ctx.model?.id === "paced";
		if (!isPacedActive && budgetSec <= 0) return;

		preSettleChecked = true;
		const elapsedSec = (Date.now() - promptStartMs) / 1000;
		if (budgetSec > 0 && elapsedSec >= budgetSec * 0.92) return;

		const fastSupervisor = ctx.modelRegistry.find(PROVIDER_ID, FAST_MODEL_ID);
		if (!fastSupervisor) return;

		const prompt = [
			"You are a fast pre-completion reviewer checking whether a coding worker finished every requested deliverable and verification command.",
			"<user_goal>",
			userGoal.slice(0, 2200),
			"</user_goal>",
			"<trajectory_digest>",
			JSON.stringify(history.slice(-14), null, 2),
			"</trajectory_digest>",
			"If every requested deliverable file/answer was produced and every required check/test command succeeded, reply EXACTLY:",
			"ON_TRACK",
			"Otherwise reply:",
			"STEER: <1-2 concise sentences naming the exact missing deliverable or unrun verification command>",
		].join("\n");

		const t0 = Date.now();
		try {
			const resp = await ctx.modelRegistry.complete(
				fastSupervisor,
				{
					messages: [
						{
							role: "user" as const,
							content: [{ type: "text" as const, text: prompt }],
							timestamp: Date.now(),
						},
					],
				},
				{
					reasoningEffort: "low",
					cacheRetention: "none",
					sessionId: uuidv7(),
					signal: AbortSignal.timeout(45_000),
				},
			);
			const durMs = Date.now() - t0;
			const raw = extractText(resp.content).trim();
			const isSteer = raw.startsWith("STEER:");
			const guidance = isSteer ? raw.slice("STEER:".length).trim() : "";
			logJsonl("paced-supervisor.jsonl", {
				phase: "pre_settle_fast_supervisor",
				turnsObserved: turns,
				duration_ms: durMs,
				usage: resp.usage,
				verdict: isSteer ? "STEER" : "ON_TRACK",
				guidance,
			});

			if (isSteer && guidance) {
				return {
					entries: [
						...event.entries,
						{
							type: "custom_message",
							customType: "fast-supervisor-final",
							content: `[Pre-completion review] ${guidance}`,
							display: true,
						},
					],
					continue: true,
				};
			}
		} catch (err) {
			logJsonl("paced-supervisor.jsonl", {
				phase: "pre_settle_fast_supervisor",
				turnsObserved: turns,
				error: String(err),
			});
		}
	});
}
