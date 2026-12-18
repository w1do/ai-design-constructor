import { ApiError } from "../../errors";
import type { BillingPeriod, CheckoutRequest, PlanCode } from "../../types";
import {
  requireBody,
  requireRole,
  requireWorkspaceAccess,
  validationError,
  type MockRoute,
} from "../context";

const planCodes: PlanCode[] = ["free", "pro", "studio"];
const periods: BillingPeriod[] = ["month", "year"];

export const billingRoutes: MockRoute[] = [
  {
    method: "GET",
    pattern: /^\/workspaces\/([^/]+)\/subscription$/,
    handle: (ctx) => {
      const workspace = requireWorkspaceAccess(ctx, ctx.params[0]);
      return ctx.db.subscriptions[workspace.id];
    },
  },
  {
    method: "POST",
    pattern: /^\/workspaces\/([^/]+)\/checkout$/,
    handle: (ctx) => {
      const workspace = requireWorkspaceAccess(ctx, ctx.params[0]);
      requireRole(workspace, ["admin"]);
      const body = requireBody<CheckoutRequest>(ctx);
      if (!planCodes.includes(body.plan)) {
        throw validationError({ plan: "Неизвестный тариф" });
      }
      if (!periods.includes(body.period)) {
        throw validationError({ period: "Неизвестный период" });
      }
      if (body.simulateFailure) {
        throw new ApiError({
          status: 402,
          code: "payment_failed",
          message: "Platega declined the payment",
          details: { provider: "platega" },
        });
      }
      const subscription = ctx.db.subscriptions[workspace.id];
      const days = body.period === "month" ? 30 : 365;
      subscription.plan = body.plan;
      subscription.period = body.period;
      subscription.status = "active";
      subscription.renewsAt = new Date(Date.now() + days * 86_400_000).toISOString();
      workspace.plan = body.plan;
      return { subscription };
    },
  },
];
