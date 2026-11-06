import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
import { createLogger } from "vite";
import {
  backendTarget,
  localBoundary,
  sanitizeReadonlyProxy,
} from "./dev/security.ts";
import { feedbackBoundary, sanitizeFeedbackProxy } from "./dev/feedback.ts";

const target = backendTarget(process.env.ARIES_API_TARGET);
const feedbackTarget = process.env.ARIES_FEEDBACK_TARGET
  ? backendTarget(process.env.ARIES_FEEDBACK_TARGET)
  : undefined;
const logger = createLogger();
const originalError = logger.error.bind(logger);
logger.error = (message, options) => {
  // Vite's default proxy error contains the requested URL (possibly an ID).
  if (
    message.includes("proxy error") ||
    message.includes("proxy socket error")
  ) {
    originalError("API local indisponível: conexão proxy falhou.", {
      timestamp: true,
    });
  } else originalError(message, options);
};
export default defineConfig({
  customLogger: logger,
  plugins: [
    feedbackBoundary(feedbackTarget),
    localBoundary(5173),
    react(),
    tailwind(),
  ],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    cors: false,
    fs: { strict: true, allow: ["."] },
    proxy: {
      ...(feedbackTarget
        ? {
            "/feedback": {
              target: feedbackTarget,
              changeOrigin: true,
              configure(proxy: import("vite").HttpProxy.ProxyServer) {
                proxy.on("proxyReq", (request) => {
                  sanitizeFeedbackProxy(request, feedbackTarget);
                });
              },
            },
          }
        : {}),
      "/api": {
        target,
        changeOrigin: true,
        configure(proxy) {
          proxy.on("proxyReq", (request) => {
            sanitizeReadonlyProxy(request, target);
          });
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    restoreMocks: true,
  },
});
