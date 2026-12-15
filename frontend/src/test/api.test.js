import { describe, it, expect } from "vitest";
import { buildQueryString } from "../services/api";

describe("api utilities", () => {
  it("builds clean query strings ignoring empty values", () => {
    const qs = buildQueryString({
      city: "Hyderabad",
      status: "",
      category: null,
      page: 2,
    });
    expect(qs).toBe("?city=Hyderabad&page=2");
  });
});
