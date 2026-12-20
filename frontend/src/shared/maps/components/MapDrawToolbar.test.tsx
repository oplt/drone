import { fireEvent, render, screen } from "@testing-library/react";
import { ThemeProvider, createTheme } from "@mui/material/styles";
import { describe, expect, it, vi } from "vitest";
import { MapDrawToolbar } from "./MapDrawToolbar";
import { routeToolToDrawMode } from "../utils/routeToolToDrawMode";

function renderToolbar(onModeChange = vi.fn(), onDelete = vi.fn(), deleteDisabled = false) {
  render(
    <ThemeProvider theme={createTheme()}>
      <MapDrawToolbar
        mode="polygon"
        tools={["polygon", "point", "none"]}
        onModeChange={onModeChange}
        onDelete={onDelete}
        deleteDisabled={deleteDisabled}
        deleteLabel="Delete drawing"
      />
    </ThemeProvider>,
  );
  return { onModeChange, onDelete };
}

describe("MapDrawToolbar", () => {
  it("shows one selected tool and sends the selected draw mode", () => {
    const { onModeChange, onDelete } = renderToolbar();
    expect(screen.getByRole("button", { name: "Polygon" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Point" })).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(screen.getByRole("button", { name: "Point" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete drawing" }));
    expect(onModeChange).toHaveBeenCalledWith("point");
    expect(onDelete).toHaveBeenCalledOnce();
  });

  it("keeps delete unavailable when there is no drawing", () => {
    const { onDelete } = renderToolbar(vi.fn(), vi.fn(), true);
    expect(screen.getByRole("button", { name: "Delete drawing" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Delete drawing" }));
    expect(onDelete).not.toHaveBeenCalled();
  });

  it("preserves route drawing's polygon mapping", () => {
    expect(routeToolToDrawMode("rectangle")).toBe("polygon");
    expect(routeToolToDrawMode("circle")).toBe("polygon");
    expect(routeToolToDrawMode("point")).toBe("point");
  });
});
