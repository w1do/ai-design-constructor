import { z } from "zod";

const envSchema = z.object({
  NEXT_PUBLIC_API_URL: z.url().default("http://localhost:8000/api/v1"),
  NEXT_PUBLIC_APP_URL: z.url().default("http://localhost:3000"),
  NEXT_PUBLIC_API_MOCKING: z.enum(["true", "false"]).optional(),
});

const parsedEnv = envSchema.safeParse({
  NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || undefined,
  NEXT_PUBLIC_APP_URL: process.env.NEXT_PUBLIC_APP_URL || undefined,
  NEXT_PUBLIC_API_MOCKING: process.env.NEXT_PUBLIC_API_MOCKING || undefined,
});

if (!parsedEnv.success) {
  const names = parsedEnv.error.issues.map((issue) => issue.path.join(".")).join(", ");
  throw new Error(`Некорректные переменные окружения: ${names}`);
}

const envData = parsedEnv.data;

export const env = {
  apiUrl: envData.NEXT_PUBLIC_API_URL.replace(/\/+$/, ""),
  appUrl: envData.NEXT_PUBLIC_APP_URL.replace(/\/+$/, ""),
  apiMocking:
    envData.NEXT_PUBLIC_API_MOCKING === undefined
      ? process.env.NODE_ENV !== "production"
      : envData.NEXT_PUBLIC_API_MOCKING === "true",
};
