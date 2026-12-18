import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { AssetsReport, ChecklistReport } from "@/shared/api/types";
import { QualityReportPanel } from "./QualityReportPanel";

const checklistReport: ChecklistReport = {
  score: 0.75,
  passed: false,
  pass_score: 1,
  autofixed: [
    {
      component: "Button",
      check: "states",
      action: "добавлены состояния: active",
    },
  ],
  components: [
    {
      component: "Button",
      score: 0.5,
      passed: false,
      checks: { icon: true, states: false },
      defects: [
        {
          component: "Button",
          check: "states",
          message: "Не хватает состояний: active",
        },
      ],
      needs_manual_work: true,
    },
  ],
};

const assetsReport: AssetsReport = {
  requested: 2,
  resolved: 0,
  mcp_available: false,
  degraded: [
    {
      component: "Button",
      kind: "gradient",
      reason: "mcp_unavailable",
      fallback: "builtin-gradient",
    },
  ],
};

describe("QualityReportPanel", () => {
  it("показывает оценку, дефекты и компоненты с ручной доработкой", () => {
    render(<QualityReportPanel checklistReport={checklistReport} assetsReport={assetsReport} />);
    expect(screen.getByRole("heading", { name: "Качество и ассеты" })).toBeInTheDocument();
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getByText("Есть дефекты")).toBeInTheDocument();
    expect(screen.getByText("Исправлено автоматически: 1")).toBeInTheDocument();
    expect(screen.getByText(/Button · states: Не хватает состояний: active/)).toBeInTheDocument();
    expect(screen.getByText("Нужна ручная доработка")).toBeInTheDocument();
    expect(screen.getByText("Button")).toBeInTheDocument();
  });

  it("показывает деградации ассетов и статус MCP", () => {
    render(<QualityReportPanel checklistReport={null} assetsReport={assetsReport} />);
    expect(screen.getByText("Получено 0 из 2")).toBeInTheDocument();
    expect(
      screen.getByText("MCP media assets недоступен — применены фолбэки"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Button · gradient: mcp_unavailable \(builtin-gradient\)/),
    ).toBeInTheDocument();
  });

  it("не рендерится без отчётов", () => {
    const { container } = render(<QualityReportPanel />);
    expect(container).toBeEmptyDOMElement();
  });
});
