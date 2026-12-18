import { ApiError } from "../../errors";
import type { CheckoutRequest, CheckoutResult, Payment } from "../../types";
import {
  requireBody,
  requireRole,
  requireWorkspace,
  validationError,
  type MockRoute,
} from "../context";
import { nextMockId } from "../db";

const planCodes = ["pro", "studio"];

export const billingRoutes: MockRoute[] = [
  {
    method: "GET",
    pattern: /^\/billing\/plans$/,
    handle: (ctx) =>
      [...ctx.db.plans].sort(
        (left, right) =>
          left.price_minor - right.price_minor || left.code.localeCompare(right.code),
      ),
  },
  {
    method: "GET",
    pattern: /^\/billing\/subscription$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      const subscription = ctx.db.subscriptions[workspace.id];
      if (!subscription) {
        throw new ApiError({ status: 404, code: "not_found", message: "Subscription not found" });
      }
      return subscription;
    },
  },
  {
    method: "POST",
    pattern: /^\/billing\/checkout$/,
    handle: (ctx): CheckoutResult => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      const body = requireBody<CheckoutRequest>(ctx);
      if (!planCodes.includes(body.plan_code)) {
        throw validationError({ plan_code: "Неизвестный тариф" });
      }
      const plan = ctx.db.plans.find((item) => item.code === body.plan_code);
      if (!plan) {
        throw validationError({ plan_code: "Неизвестный тариф" });
      }
      const now = new Date().toISOString();
      const paymentId = nextMockId(ctx.db, "payment");
      const failed = ctx.db.checkoutFailure;
      const payment: Payment = {
        id: paymentId,
        plan_code: plan.code,
        amount_minor: plan.price_minor,
        currency: plan.currency,
        status: failed ? "failed" : "pending",
        failure_reason: failed ? "Не удалось создать платёж у провайдера" : null,
        message: failed ? "Не удалось создать платёж у провайдера" : "Ожидаем подтверждение оплаты",
        created_at: now,
        paid_at: null,
      };
      const payments = ctx.db.payments[workspace.id] ?? [];
      ctx.db.payments[workspace.id] = [payment, ...payments];
      return {
        ...payment,
        payment_url: failed ? null : `/billing/success?payment_id=${paymentId}`,
      };
    },
  },
  {
    method: "GET",
    pattern: /^\/billing\/payments$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      return { data: ctx.db.payments[workspace.id] ?? [], next_cursor: null };
    },
  },
];
