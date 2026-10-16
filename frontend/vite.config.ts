import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
import { createLogger } from "vite";
import { backendTarget, localBoundary } from "./dev/security.ts";

const target = backendTarget(process.env.ARIES_API_TARGET);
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
  plugins: [localBoundary(5173), react(), tailwind()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    cors: false,
    fs: { strict: true, allow: ["."] },
    proxy: {
      "/api": {
        target,
        changeOrigin: true,
        configure(proxy) {
          proxy.on("proxyReq", (request) => {
            request.setHeader("Origin", target);
            request.removeHeader("cookie");
            request.removeHeader("authorization");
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
