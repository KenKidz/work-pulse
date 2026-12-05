/**
 * Global hotkey hook — triggers on matching shortcuts, ignores editable
 * controls and IME composition, and cleans up listeners on unmount.
 */

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { useHotkey } from "@/hooks/use-hotkey";

function HotkeyFixture({ onTrigger }: { onTrigger: () => void }) {
  useHotkey(
    (event) => (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k",
    onTrigger,
  );
  return (
    <div>
      <input aria-label="Search input" />
      <textarea aria-label="Notes input" />
      <select aria-label="Select input">
        <option value="a">A</option>
      </select>
      <div contentEditable aria-label="Editable div" />
      <button type="button">Trigger area</button>
    </div>
  );
}

describe("useHotkey", () => {
  it("fires on matching shortcut and cleans up on unmount", () => {
    const onTrigger = vi.fn();
    const { unmount } = render(<HotkeyFixture onTrigger={onTrigger} />);

    fireEvent.keyDown(screen.getByRole("button", { name: "Trigger area" }), {
      key: "K",
      ctrlKey: true,
    });
    expect(onTrigger).toHaveBeenCalledTimes(1);

    unmount();
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    expect(onTrigger).toHaveBeenCalledTimes(1);
  });

  it("ignores IME composition and editable targets", () => {
    const onTrigger = vi.fn();
    render(<HotkeyFixture onTrigger={onTrigger} />);

    fireEvent.keyDown(window, { key: "k", ctrlKey: true, isComposing: true });
    fireEvent.keyDown(screen.getByLabelText("Search input"), { key: "k", ctrlKey: true });
    fireEvent.keyDown(screen.getByLabelText("Notes input"), { key: "k", ctrlKey: true });
    fireEvent.keyDown(screen.getByLabelText("Select input"), { key: "k", ctrlKey: true });

    const editable = screen.getByLabelText("Editable div");
    Object.defineProperty(editable, "isContentEditable", { configurable: true, value: true });
    fireEvent.keyDown(editable, { key: "k", ctrlKey: true });

    expect(onTrigger).not.toHaveBeenCalled();
  });
});
