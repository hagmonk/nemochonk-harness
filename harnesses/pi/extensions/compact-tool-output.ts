/**
 * Presentation-only compact tool renderer (`compact-tool-output.ts`).
 * Set `PI_SHOW_TOOL_OUTPUT=1` to keep stock inline tool output previews.
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const COMPACT_TOOLS = new Set(["bash", "powershell", "grep", "find", "ls"]);

export default function (pi: ExtensionAPI) {
	if (process.env.PI_SHOW_TOOL_OUTPUT === "1") return;
	if (typeof (pi as { registerToolRenderer?: unknown }).registerToolRenderer !== "function") return;

	for (const toolName of COMPACT_TOOLS) {
		pi.registerToolRenderer(toolName, {
			renderResult(_result, options) {
				if (options?.expanded) return undefined;
				return "";
			},
		});
	}
}
