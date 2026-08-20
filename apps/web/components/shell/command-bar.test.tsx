// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CommandBar } from "./command-bar";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

describe("CommandBar", () => {
  beforeEach(() => push.mockClear());

  function openWithShortcut() {
    fireEvent.keyDown(document, { key: "k", metaKey: true });
  }

  it("stays closed until asked", () => {
    render(<CommandBar />);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: /ask jarvis/i })).toBeTruthy();
  });

  it("opens on ⌘K and closes on Escape", () => {
    render(<CommandBar />);
    openWithShortcut();
    const input = screen.getByRole("combobox");
    expect(screen.getByRole("dialog")).toBeTruthy();

    fireEvent.keyDown(input, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("filters commands and navigates on Enter", () => {
    render(<CommandBar />);
    openWithShortcut();
    const input = screen.getByRole("combobox");

    fireEvent.change(input, { target: { value: "task" } });
    const options = screen.getAllByRole("option");
    expect(options).toHaveLength(1);
    expect(options[0].textContent).toContain("Go to Tasks");

    fireEvent.keyDown(input, { key: "Enter" });
    expect(push).toHaveBeenCalledWith("/tasks");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("wraps arrow-key selection around the list", () => {
    render(<CommandBar />);
    openWithShortcut();
    const input = screen.getByRole("combobox");

    fireEvent.keyDown(input, { key: "ArrowUp" });
    const options = screen.getAllByRole("option");
    expect(options[options.length - 1].getAttribute("aria-selected")).toBe("true");
  });

  it("admits it cannot answer questions yet instead of faking one", () => {
    render(<CommandBar />);
    openWithShortcut();
    const input = screen.getByRole("combobox");

    fireEvent.change(input, { target: { value: "what should I focus on?" } });
    expect(screen.queryAllByRole("option")).toHaveLength(0);
    expect(screen.getByTestId("jarvis-state").textContent).toMatch(/lands in E5/i);

    // Enter must not navigate or pretend to answer.
    fireEvent.keyDown(input, { key: "Enter" });
    expect(push).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog")).toBeTruthy();
  });

  it("hands free-text questions to the agent once E5 supplies one", () => {
    const onAsk = vi.fn();
    render(<CommandBar onAsk={onAsk} />);
    openWithShortcut();
    const input = screen.getByRole("combobox");

    fireEvent.change(input, { target: { value: "what should I focus on?" } });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(onAsk).toHaveBeenCalledWith("what should I focus on?");
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
