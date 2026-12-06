import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "./App";

describe("App", () => {
  it("renders TaskFlow tagline", () => {
    render(<App />);
    expect(
      screen.getByText(/Plan smarter\. Collaborate better\. Deliver faster\./i)
    ).toBeInTheDocument();
  });
});
