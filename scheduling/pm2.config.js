/**
 * pm2.config.js — PM2 ecosystem for AI Employee
 *
 * Usage:
 *   pm2 start scheduling/pm2.config.js
 *   pm2 list
 *   pm2 logs
 *   pm2 save              # persist across reboots
 *   pm2 startup           # register PM2 as system service
 */

// Resolve the project root from this file's own location, so PM2 works
// wherever the repo is cloned. Override with AI_EMPLOYEE_ROOT if needed.
const path = require("path");
const ROOT = process.env.AI_EMPLOYEE_ROOT || path.resolve(__dirname, "..");

module.exports = {
  apps: [
    // -----------------------------------------------------------------------
    // Orchestrator — core dispatcher, watches Needs_Action and Approved
    // -----------------------------------------------------------------------
    {
      name: "orchestrator",
      script: "orchestrator/orchestrator.py",
      interpreter: "python",
      cwd: ROOT,
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 5000,
      env: {
        VAULT_PATH: `${ROOT}\\AI_Employee_Vault`,
        DRY_RUN: "false",
        CHECK_INTERVAL: "30",
      },
      error_file: `${ROOT}\\logs\\orchestrator-error.log`,
      out_file: `${ROOT}\\logs\\orchestrator-out.log`,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },

    // -----------------------------------------------------------------------
    // Gmail Watcher — monitors inbox for priority emails
    // -----------------------------------------------------------------------
    {
      name: "gmail-watcher",
      script: "watchers/gmail_watcher.py",
      interpreter: "python",
      cwd: ROOT,
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 10000,
      env: {
        VAULT_PATH: `${ROOT}\\AI_Employee_Vault`,
        GMAIL_CREDENTIALS_PATH: `${ROOT}\\credentials\\gmail_credentials.json`,
      },
      error_file: `${ROOT}\\logs\\gmail-watcher-error.log`,
      out_file: `${ROOT}\\logs\\gmail-watcher-out.log`,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },

    // -----------------------------------------------------------------------
    // WhatsApp Watcher — Playwright-based, headless=False
    // NOTE: Requires display/desktop environment. Disable on headless servers.
    // -----------------------------------------------------------------------
    {
      name: "whatsapp-watcher",
      script: "watchers/whatsapp_watcher.py",
      interpreter: "python",
      cwd: ROOT,
      autorestart: true,
      watch: false,
      max_restarts: 5,
      restart_delay: 30000,  // 30s delay — QR scan protection
      env: {
        VAULT_PATH: `${ROOT}\\AI_Employee_Vault`,
        WHATSAPP_SESSION_PATH: `${ROOT}\\sessions\\whatsapp`,
      },
      error_file: `${ROOT}\\logs\\whatsapp-watcher-error.log`,
      out_file: `${ROOT}\\logs\\whatsapp-watcher-out.log`,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },

    // -----------------------------------------------------------------------
    // Filesystem Watcher — monitors local folders for new files
    // -----------------------------------------------------------------------
    {
      name: "filesystem-watcher",
      script: "watchers/filesystem_watcher.py",
      interpreter: "python",
      cwd: ROOT,
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 5000,
      env: {
        VAULT_PATH: `${ROOT}\\AI_Employee_Vault`,
      },
      error_file: `${ROOT}\\logs\\filesystem-watcher-error.log`,
      out_file: `${ROOT}\\logs\\filesystem-watcher-out.log`,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },

    // -----------------------------------------------------------------------
    // Watchdog — monitors all other processes and auto-restarts via PID files
    // -----------------------------------------------------------------------
    {
      name: "watchdog",
      script: "orchestrator/watchdog.py",
      interpreter: "python",
      cwd: ROOT,
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 3000,
      env: {
        VAULT_PATH: `${ROOT}\\AI_Employee_Vault`,
      },
      error_file: `${ROOT}\\logs\\watchdog-error.log`,
      out_file: `${ROOT}\\logs\\watchdog-out.log`,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },

    // -----------------------------------------------------------------------
    // Dashboard — Web UI at http://localhost:8765
    // -----------------------------------------------------------------------
    {
      name: "dashboard",
      script: "dashboard/server.py",
      interpreter: "python",
      cwd: ROOT,
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 3000,
      env: {
        VAULT_PATH: `${ROOT}\\AI_Employee_Vault`,
        DASHBOARD_PORT: "8765",
      },
      error_file: `${ROOT}\\logs\\dashboard-error.log`,
      out_file: `${ROOT}\\logs\\dashboard-out.log`,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },
  ],
};
