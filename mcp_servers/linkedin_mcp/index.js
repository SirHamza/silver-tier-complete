/**
 * linkedin_mcp/index.js — LinkedIn MCP Server
 *
 * Tools exposed:
 *   create_post       — Publish a post via /rest/posts (LinkedIn-Version: 202502)
 *   get_feed          — Fetch recent posts by the authenticated user
 *   get_notifications — Fetch recent notifications
 *
 * Auth:
 *   Set LINKEDIN_ACCESS_TOKEN and LINKEDIN_PERSON_URN in .env
 *   Person URN format: "urn:li:person:XXXXXXXX"
 *   Token: OAuth2 access token with r_liteprofile, w_member_social, r_emailaddress scopes
 */

import "dotenv/config";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

const ACCESS_TOKEN = process.env.LINKEDIN_ACCESS_TOKEN;
const PERSON_URN = process.env.LINKEDIN_PERSON_URN; // e.g. "urn:li:person:ABC123"
const LINKEDIN_VERSION = "202502";
const BASE_URL = "https://api.linkedin.com";

// Safety switch. Mirrors orchestrator.py: while true, write actions are
// described but never performed. Defaults to true.
const DRY_RUN = (process.env.DRY_RUN ?? "true").toLowerCase() === "true";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function linkedinHeaders() {
  return {
    Authorization: `Bearer ${ACCESS_TOKEN}`,
    "Content-Type": "application/json",
    "LinkedIn-Version": LINKEDIN_VERSION,
    "X-Restli-Protocol-Version": "2.0.0",
  };
}

async function linkedinFetch(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const res = await fetch(url, {
    headers: linkedinHeaders(),
    ...options,
  });
  const text = await res.text();
  let body;
  try {
    body = JSON.parse(text);
  } catch {
    body = text;
  }
  return { status: res.status, ok: res.ok, body };
}

async function resolvePersonUrn() {
  if (PERSON_URN) return PERSON_URN;
  // Fallback: resolve from /v2/userinfo
  const res = await linkedinFetch("/v2/userinfo");
  if (!res.ok) throw new Error(`Could not resolve person URN: ${JSON.stringify(res.body)}`);
  return `urn:li:person:${res.body.sub}`;
}

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------

const server = new McpServer({
  name: "linkedin",
  version: "1.0.0",
});

// ---- create_post -----------------------------------------------------------

server.tool(
  "create_post",
  {
    text: z.string().describe("Post text content (max 3000 characters)"),
    visibility: z
      .enum(["PUBLIC", "CONNECTIONS"])
      .optional()
      .default("PUBLIC")
      .describe("Post visibility"),
  },
  async ({ text, visibility }) => {
    if (DRY_RUN) {
      return {
        content: [{ type: "text", text: JSON.stringify({ dry_run: true, visibility, message: `Would post to LinkedIn: "${text.slice(0, 80)}"` }) }],
      };
    }

    try {
      const authorUrn = await resolvePersonUrn();
      const payload = {
        author: authorUrn,
        commentary: text,
        visibility: visibility,
        distribution: {
          feedDistribution: "MAIN_FEED",
          targetEntities: [],
          thirdPartyDistributionChannels: [],
        },
        lifecycleState: "PUBLISHED",
        isReshareDisabledByAuthor: false,
      };

      const res = await linkedinFetch("/rest/posts", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (res.status === 201) {
        return {
          content: [
            {
              type: "text",
              text: JSON.stringify({ success: true, status: 201, message: "Post published" }),
            },
          ],
        };
      }

      return {
        isError: true,
        content: [
          {
            type: "text",
            text: `create_post failed (HTTP ${res.status}): ${JSON.stringify(res.body)}`,
          },
        ],
      };
    } catch (err) {
      return {
        isError: true,
        content: [{ type: "text", text: `create_post error: ${err.message}` }],
      };
    }
  }
);

// ---- get_feed --------------------------------------------------------------

server.tool(
  "get_feed",
  {
    count: z.number().optional().default(10).describe("Number of posts to return"),
  },
  async ({ count }) => {
    try {
      const authorUrn = await resolvePersonUrn();
      const encoded = encodeURIComponent(authorUrn);
      const res = await linkedinFetch(
        `/rest/posts?q=authorAndCriteria&author=${encoded}&count=${count}`
      );

      if (!res.ok) {
        return {
          isError: true,
          content: [
            {
              type: "text",
              text: `get_feed failed (HTTP ${res.status}): ${JSON.stringify(res.body)}`,
            },
          ],
        };
      }

      return {
        content: [{ type: "text", text: JSON.stringify(res.body) }],
      };
    } catch (err) {
      return {
        isError: true,
        content: [{ type: "text", text: `get_feed error: ${err.message}` }],
      };
    }
  }
);

// ---- get_notifications -----------------------------------------------------

server.tool(
  "get_notifications",
  {
    count: z.number().optional().default(10).describe("Number of notifications to return"),
  },
  async ({ count }) => {
    try {
      const actorUrn = await resolvePersonUrn();
      const encoded = encodeURIComponent(actorUrn);
      const res = await linkedinFetch(
        `/rest/notifications?q=actorAndCriteria&actor=${encoded}&count=${count}`
      );

      if (!res.ok) {
        return {
          isError: true,
          content: [
            {
              type: "text",
              text: `get_notifications failed (HTTP ${res.status}): ${JSON.stringify(res.body)}`,
            },
          ],
        };
      }

      return {
        content: [{ type: "text", text: JSON.stringify(res.body) }],
      };
    } catch (err) {
      return {
        isError: true,
        content: [{ type: "text", text: `get_notifications error: ${err.message}` }],
      };
    }
  }
);

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

const transport = new StdioServerTransport();
await server.connect(transport);
