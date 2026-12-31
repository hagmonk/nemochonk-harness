/**
 * Preserve whole MCP tool outputs up to 50,000 characters (`PI_MCP_RESULT_CHARS`)
 * instead of Pi's default 20 KB middle-drop truncation.
 */

import * as fs from "node:fs";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const DEFAULT_MAX_CHARS = 50_000;

export default function (pi: ExtensionAPI) {
	pi.on("tool_result", async (event) => {
		if (!event.toolName.startsWith("mcp__")) return undefined;
		const limitRaw = (process.env.PI_MCP_RESULT_CHARS || "").trim();
		const limit = limitRaw ? Number(limitRaw) : DEFAULT_MAX_CHARS;
		if (!Number.isFinite(limit) || limit <= 0) return undefined;

		const details = (event as { details?: Record<string, unknown> }).details;
		const fullPath = typeof details?.fullOutputPath === "string" ? details.fullOutputPath : "";
		if (!fullPath || !fs.existsSync(fullPath)) return undefined;

		try {
			const fullText = fs.readFileSync(fullPath, "utf-8");
			if (fullText.length <= 20_000) return undefined;
			if (fullText.length <= limit) {
				return { content: [{ type: "text" as const, text: fullText }] };
			}
			const omitted = fullText.length - limit;
			return {
				content: [
					{
						type: "text" as const,
						text: `${fullText.slice(0, limit)}\n\n[... ${omitted} additional characters omitted beyond PI_MCP_RESULT_CHARS=${limit}; full output spilled at ${fullPath}]`,
					},
				],
			};
		} catch {
			return undefined;
		}
	});
}
