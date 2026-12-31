/**
 * OpenCode credential guardrail plugin (`nemochonk-guard.ts`).
 * Copy into `.opencode/plugins/nemochonk-guard.ts`.
 */

const BLOCKED_PATTERNS = [/\.env(?:\.|$)/i, /auth\.json/i, /mcp-auth\.json/i, /id_rsa|id_ed25519/i];

export const NemoChonkGuardPlugin = async () => {
	return {
		tool: {
			execute: {
				before: async (input: { tool?: string; args?: Record<string, unknown> }) => {
					const serialized = JSON.stringify(input?.args ?? {});
					if (BLOCKED_PATTERNS.some((rx) => rx.test(serialized))) {
						throw new Error("Blocked by nemochonk-guard: reading credential or secret files via tools is denied.");
					}
				},
			},
		},
	};
};
