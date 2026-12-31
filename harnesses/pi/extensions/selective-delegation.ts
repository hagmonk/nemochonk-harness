/**
 * Selective Delegation Extension (`selective-delegation.ts`)
 *
 * Exposes `consult_architect`, backed out-of-band (`cacheRetention: "none"`) by
 * `<provider>/nemochonk-architect` (`max` effort, 4096-token thinking cap,
 * 120-second client timeout) so fast low-effort loops can resolve non-obvious
 * schema, architectural, or datasheet ambiguities in ~15-30s without evicting
 * their conversation KV cache.
 */

import * as fs from "node:fs";
import * as path from "node:path";
import { uuidv7 } from "@earendil-works/pi-ai";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";

const PROVIDER_ID = (process.env.NEMOCHONK_PROVIDER || "nemochonk").trim();
const ARCHITECT_MODEL_ID = (process.env.NEMOCHONK_ARCHITECT_MODEL || "nemochonk-architect").trim();
const DEEP_MODEL_ID = (process.env.NEMOCHONK_DEEP_MODEL || "nemochonk-deep").trim();
const FAST_MODEL_ID = (process.env.NEMOCHONK_FAST_MODEL || "nemochonk-fast").trim();
const CONSULT_TIMEOUT_MS = 120_000;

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

function logDelegation(entry: Record<string, unknown>): void {
	const logDir = (process.env.PI_ORCHESTRATOR_LOG_DIR || "").trim();
	if (!logDir) return;
	try {
		fs.mkdirSync(logDir, { recursive: true });
		fs.appendFileSync(
			path.join(logDir, "selective-delegation.jsonl"),
			JSON.stringify({ ts: Date.now() / 1000, ...entry }) + "\n",
		);
	} catch {
		// ignore optional telemetry write errors
	}
}

export default function (pi: ExtensionAPI) {
	pi.on("before_agent_start", async (event, ctx) => {
		const isLocalFastLane =
			ctx.model?.provider === PROVIDER_ID &&
			(ctx.model?.id === "paced" || ctx.model?.id === FAST_MODEL_ID);
		if (isLocalFastLane && Array.isArray(event.systemPromptOptions?.promptGuidelines)) {
			event.systemPromptOptions.promptGuidelines.push(
				"Call `consult_architect` selectively (1-3 times on complex tasks) when making non-obvious schema/taxonomy design choices, interpreting hardware datasheet nuances, or resolving tricky validation errors; perform routine searches, file reads, and edits directly.",
			);
		}
	});

	pi.registerTool({
		name: "consult_architect",
		label: "Consult Architect",
		description:
			"Delegate a focused architectural, schema-design, hardware-verification, or debugging question to the bounded deep-reasoning architect target (`max` effort, 4096-token thinking cap). Pass concise relevant evidence; returns a concrete recommendation.",
		parameters: Type.Object({
			question: Type.String({
				description: "Specific technical question or design decision to resolve.",
			}),
			evidence: Type.String({
				description: "Concise relevant facts, schema snippets, or error messages (do not paste huge files).",
			}),
		}),
		async execute(_toolCallId, params, signal, _onUpdate, ctx) {
			const architect =
				ctx.modelRegistry.find(PROVIDER_ID, ARCHITECT_MODEL_ID) ??
				ctx.modelRegistry.find(PROVIDER_ID, DEEP_MODEL_ID) ??
				ctx.modelRegistry.find(PROVIDER_ID, FAST_MODEL_ID);
			if (!architect) {
				return {
					content: [{ type: "text", text: `Error: ${PROVIDER_ID}/${ARCHITECT_MODEL_ID} model not found in registry.` }],
					isError: true,
					details: {},
				};
			}

			const prompt = [
				"You are a senior hardware + software architect assisting a fast execution agent.",
				"Answer concisely, accurately, and concretely with exact field values or file changes required.",
				"Never invent unverified hardware pinouts, specs, or identifiers.",
				"",
				"<question>",
				params.question,
				"</question>",
				"",
				"<evidence>",
				params.evidence.slice(0, 12_000),
				"</evidence>",
			].join("\n");

			const timeoutSignal = AbortSignal.timeout(CONSULT_TIMEOUT_MS);
			const combinedSignal = signal ? AbortSignal.any([signal, timeoutSignal]) : timeoutSignal;

			const t0 = Date.now();
			const response = await ctx.modelRegistry.complete(
				architect,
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
					reasoningEffort: "max",
					cacheRetention: "none",
					sessionId: uuidv7(),
					signal: combinedSignal,
				},
			);
			const durMs = Date.now() - t0;
			const answer = extractText(response.content).trim();

			logDelegation({
				target: architect.id,
				question: params.question.slice(0, 400),
				evidence_chars: params.evidence.length,
				duration_ms: durMs,
				usage: response.usage,
				answer_chars: answer.length,
			});

			return {
				content: [{ type: "text", text: answer || "(Empty architect response)" }],
				details: { target: architect.id, durationMs: durMs },
			};
		},
	});
}
