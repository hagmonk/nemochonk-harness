/**
 * Tool guardrails for credential isolation and Harmony-syntax model loops.
 *
 * Blocks tool access to Pi OAuth grant files (`mcp-auth.json`, `auth.json`) and
 * bounds invented OpenAI Harmony recipient/template syntax (`to=functions.*`,
 * `multi_tool_use.parallel`, `### Target channels`) inside `[THINK]`. The first
 * offending non-search batch is blocked with a recovery notice; a second
 * offending round aborts the runaway turn.
 */

import type { AssistantMessage } from "@earendil-works/pi-ai";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";

const HARMONY_PATTERNS = [
	/to\s*=\s*(?:functions|multi_tool_use)\s*\./i,
	/###\s*Target channels/i,
	/multi_tool_use\.parallel/i,
];

const CREDENTIAL_PATTERNS = [
	/mcp-auth(?:\.json)?/i,
	/\bauth\.json\b/i,
	/(?:\.pi[\\/]agent|PI_CODING_AGENT_DIR)/i,
];

function inputText(input: unknown): string {
	if (typeof input === "string") return input;
	try {
		return JSON.stringify(input) ?? "";
	} catch {
		return String(input);
	}
}

export function referencesPiCredentials(input: unknown): boolean {
	return CREDENTIAL_PATTERNS.some((pattern) => pattern.test(inputText(input)));
}

export function containsHarmonyHallucination(message: AssistantMessage): boolean {
	return message.content.some((part) => {
		if (part.type !== "thinking") return false;
		return HARMONY_PATTERNS.some((pattern) => pattern.test(part.thinking));
	});
}

function hasVisibleAssistantText(message: AssistantMessage): boolean {
	return message.content.some((part) => part.type === "text" && part.text.trim().length > 0);
}

function latestAssistantEntry(ctx: ExtensionContext): { id: string; message: AssistantMessage } | undefined {
	const entries = ctx.sessionManager.getEntries();
	for (let i = entries.length - 1; i >= 0; i--) {
		const entry = entries[i];
		if (entry.type === "message" && entry.message.role === "assistant") {
			return { id: entry.id, message: entry.message as AssistantMessage };
		}
	}
	return undefined;
}

function blockTool(reason: string) {
	return { block: true as const, reason, terminate: true as const };
}

export default function (pi: ExtensionAPI) {
	let toolSearchSucceeded = false;
	let harmonyTurns = 0;
	let lastHarmonyEntryId = "";

	pi.on("before_agent_start", async (event) => {
		if (event.messageType === "user" && event.prompt) {
			harmonyTurns = 0;
			lastHarmonyEntryId = "";
		}
	});

	pi.on("tool_result", async (event) => {
		if (event.toolName === "tool_search" && !event.isError) {
			toolSearchSucceeded = true;
		}
	});

	function noteHarmony(entryId: string): number {
		if (entryId !== lastHarmonyEntryId) {
			lastHarmonyEntryId = entryId;
			harmonyTurns += 1;
		}
		return harmonyTurns;
	}

	pi.on("tool_call", async (event, ctx) => {
		if (referencesPiCredentials(event.input)) {
			return blockTool(
				"Blocked: Pi OAuth grant files and the Pi agent directory are not readable through tools. Use native MCP tools; do not read, copy, or extract credentials.",
			);
		}

		if (event.toolName === "tool_search") return undefined;
		const current = latestAssistantEntry(ctx);
		if (!current || !containsHarmonyHallucination(current.message)) return undefined;

		const harmonyCount = noteHarmony(current.id);
		if (harmonyCount >= 2) {
			ctx.abort();
			return blockTool(
				"Stopped repeated Harmony-syntax hallucination. Return to the persisted user request and use only tools declared in this session.",
			);
		}
		if (toolSearchSucceeded) {
			return blockTool(
				"Harmony recipient/template syntax in thinking is not a tool call. Use the loaded MCP tool directly or report that its result is unavailable; do not invent bash or curl requests.",
			);
		}
		return blockTool(
			"Harmony recipient/template syntax in thinking is not a tool call. Call tool_search if declared to load deferred MCP tools, use only tools currently declared in this session, or report plainly that the required tool is unavailable.",
		);
	});

	pi.on("turn_end", async (event, ctx) => {
		if (event.message?.role !== "assistant") return;
		if (!containsHarmonyHallucination(event.message)) {
			harmonyTurns = 0;
			lastHarmonyEntryId = "";
			return;
		}
		const harmonyCount = noteHarmony(event.messageEntryId);
		if (harmonyCount >= 2) {
			ctx.abort();
			return;
		}
		if ((event.toolResults ?? []).length === 0 && (toolSearchSucceeded || !hasVisibleAssistantText(event.message))) {
			return {
				entries: [
					...event.entries,
					{
						type: "custom_message" as const,
						customType: "tool-guardrails-recovery",
						content:
							"Recovery required: remove invented Harmony recipient syntax, use only declared tools (or those returned by tool_search), and answer the persisted user request.",
						display: false,
					},
				],
				continue: true,
			};
		}
	});
}
