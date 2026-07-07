// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { QuickAdd } from "./quick-add";

describe("QuickAdd", () => {
  it("submits title, due date, and priority through the action", async () => {
    const action = vi.fn().mockResolvedValue(undefined);
    render(<QuickAdd action={action} />);

    fireEvent.change(screen.getByLabelText("Task title"), {
      target: { value: "Buy milk" },
    });
    fireEvent.change(screen.getByLabelText("Due date"), {
      target: { value: "2026-07-08" },
    });
    fireEvent.change(screen.getByLabelText("Priority"), {
      target: { value: "high" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));

    await waitFor(() => expect(action).toHaveBeenCalledTimes(1));
    const formData = action.mock.calls[0][0] as FormData;
    expect(formData.get("title")).toBe("Buy milk");
    expect(formData.get("due")).toBe("2026-07-08");
    expect(formData.get("priority")).toBe("high");
  });

  it("resets the form after a successful add", async () => {
    const action = vi.fn().mockResolvedValue(undefined);
    render(<QuickAdd action={action} />);

    const title = screen.getByLabelText<HTMLInputElement>("Task title");
    fireEvent.change(title, { target: { value: "Ephemeral" } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));

    await waitFor(() => expect(title.value).toBe(""));
  });
});
