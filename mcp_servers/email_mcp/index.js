/**
 * email_mcp/index.js — Email MCP Server
 *
 * Tools exposed:
 *   send_email   — Send via nodemailer + Gmail OAuth2
 *   draft_email  — Save to Gmail Drafts folder (RFC2822 raw)
 *   list_drafts  — List existing draft IDs/subjects
 *
 * OAuth2 setup:
 *   Set GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN in .env
 *   OR point GMAIL_CREDENTIALS_PATH at a JSON file with those keys.
 */

import "dotenv/config";
import fs from "fs";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { google } from "googleapis";
import nodemailer from "nodemailer";
import { z } from "zod";

// Safety switch. Mirrors orchestrator.py: while true, write actions are
// described but never performed. Defaults to true.
const DRY_RUN = (process.env.DRY_RUN ?? "true").toLowerCase() === "true";

// ---------------------------------------------------------------------------
// OAuth2 credentials
// ---------------------------------------------------------------------------

function loadCredentials() {
  const credPath = process.env.GMAIL_CREDENTIALS_PATH;
  if (credPath && fs.existsSync(credPath)) {
    const raw = JSON.parse(fs.readFileSync(credPath, "utf8"));
    return {
      clientId: raw.client_id || raw.clientId,
      clientSecret: raw.client_secret || raw.clientSecret,
      refreshToken: raw.refresh_token || raw.refreshToken,
      userEmail: raw.user_email || raw.userEmail || process.env.GMAIL_USER_EMAIL,
    };
  }
  return {
    clientId: process.env.GMAIL_CLIENT_ID,
    clientSecret: process.env.GMAIL_CLIENT_SECRET,
    refreshToken: process.env.GMAIL_REFRESH_TOKEN,
    userEmail: process.env.GMAIL_USER_EMAIL,
  };
}

const creds = loadCredentials();

const oauth2Client = new google.auth.OAuth2(
  creds.clientId,
  creds.clientSecret,
  "https://developers.google.com/oauthplayground"
);
oauth2Client.setCredentials({ refresh_token: creds.refreshToken });

const gmail = google.gmail({ version: "v1", auth: oauth2Client });

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function getAccessToken() {
  const { token } = await oauth2Client.getAccessToken();
  return token;
}

function encodeRfc2822(to, subject, body, cc, isHtml) {
  const contentType = isHtml ? "text/html" : "text/plain";
  const ccHeader = cc ? `Cc: ${cc}\r\n` : "";
  const raw =
    `From: ${creds.userEmail}\r\n` +
    `To: ${to}\r\n` +
    ccHeader +
    `Subject: ${subject}\r\n` +
    `MIME-Version: 1.0\r\n` +
    `Content-Type: ${contentType}; charset=UTF-8\r\n\r\n` +
    body;
  return Buffer.from(raw).toString("base64url");
}

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------

const server = new McpServer({
  name: "email",
  version: "1.0.0",
});

// ---- send_email ------------------------------------------------------------

server.tool(
  "send_email",
  {
    to: z.string().email().describe("Recipient email address"),
    subject: z.string().describe("Email subject line"),
    body: z.string().describe("Email body (plain text or HTML)"),
    cc: z.string().optional().describe("CC recipients (comma-separated)"),
    is_html: z.boolean().optional().default(false).describe("Set true if body is HTML"),
  },
  async ({ to, subject, body, cc, is_html }) => {
    if (DRY_RUN) {
      return {
        content: [{ type: "text", text: JSON.stringify({ dry_run: true, message: `Would send email to ${to}: "${subject}"` }) }],
      };
    }

    try {
      const accessToken = await getAccessToken();
      const transporter = nodemailer.createTransport({
        service: "gmail",
        auth: {
          type: "OAuth2",
          user: creds.userEmail,
          clientId: creds.clientId,
          clientSecret: creds.clientSecret,
          refreshToken: creds.refreshToken,
          accessToken,
        },
      });

      const info = await transporter.sendMail({
        from: creds.userEmail,
        to,
        cc,
        subject,
        [is_html ? "html" : "text"]: body,
      });

      return {
        content: [
          {
            type: "text",
            text: JSON.stringify({ success: true, messageId: info.messageId }),
          },
        ],
      };
    } catch (err) {
      return {
        isError: true,
        content: [{ type: "text", text: `send_email failed: ${err.message}` }],
      };
    }
  }
);

// ---- draft_email -----------------------------------------------------------

server.tool(
  "draft_email",
  {
    to: z.string().describe("Recipient email address"),
    subject: z.string().describe("Email subject line"),
    body: z.string().describe("Email body"),
    cc: z.string().optional().describe("CC recipients"),
    is_html: z.boolean().optional().default(false),
  },
  async ({ to, subject, body, cc, is_html }) => {
    try {
      const raw = encodeRfc2822(to, subject, body, cc, is_html);
      const res = await gmail.users.drafts.create({
        userId: "me",
        requestBody: { message: { raw } },
      });
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify({ success: true, draftId: res.data.id }),
          },
        ],
      };
    } catch (err) {
      return {
        isError: true,
        content: [{ type: "text", text: `draft_email failed: ${err.message}` }],
      };
    }
  }
);

// ---- list_drafts -----------------------------------------------------------

server.tool(
  "list_drafts",
  {
    max_results: z.number().optional().default(10).describe("Max drafts to return"),
  },
  async ({ max_results }) => {
    try {
      const res = await gmail.users.drafts.list({
        userId: "me",
        maxResults: max_results,
      });
      const drafts = res.data.drafts || [];
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify({ success: true, drafts }),
          },
        ],
      };
    } catch (err) {
      return {
        isError: true,
        content: [{ type: "text", text: `list_drafts failed: ${err.message}` }],
      };
    }
  }
);

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

const transport = new StdioServerTransport();
await server.connect(transport);
