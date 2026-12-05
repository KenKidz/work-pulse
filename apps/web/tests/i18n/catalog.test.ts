/**
 * Catalog parity — `en` is the source of truth for the message shape and `vi`
 * must mirror it exactly. A missing translation, mismatched ICU placeholder, or
 * invalid ICU syntax is a gate failure, not a silent English leak.
 */

import { createTranslator } from "use-intl";
import { describe, expect, it } from "vitest";

import en from "@/messages/en";
import vi from "@/messages/vi";

type Tree = { [key: string]: string | Tree };

function keyPaths(tree: Tree, prefix = ""): string[] {
  return Object.entries(tree).flatMap(([key, value]) => {
    const path = prefix === "" ? key : `${prefix}.${key}`;
    return typeof value === "string" ? [path] : keyPaths(value, path);
  });
}

function leafEntries(tree: Tree, prefix = ""): Array<[string, string]> {
  return Object.entries(tree).flatMap(([key, value]) => {
    const path = prefix === "" ? key : `${prefix}.${key}`;
    return typeof value === "string" ? [[path, value]] : leafEntries(value, path);
  });
}

function icuPlaceholders(message: string): Map<string, "number" | "string"> {
  const vars = new Map<string, "number" | "string">();
  for (const match of message.matchAll(/\{([a-zA-Z0-9_]+)(?:\s*,\s*(plural|selectordinal|number))?/g)) {
    const name = match[1];
    if (!name) continue;
    const isNumeric = Boolean(match[2]);
    const prev = vars.get(name);
    vars.set(name, isNumeric || prev === "number" ? "number" : "string");
  }
  return vars;
}

describe("message catalogs", () => {
  it("exposes the same key set in every locale", () => {
    const english = keyPaths(en as unknown as Tree).sort();
    const vietnamese = keyPaths(vi as unknown as Tree).sort();
    expect(vietnamese).toEqual(english);
  });

  it("has no empty or whitespace-only message", () => {
    for (const [locale, tree] of [
      ["en", en],
      ["vi", vi],
    ] as const) {
      for (const [key, value] of leafEntries(tree as unknown as Tree)) {
        expect(value.trim(), `${locale}:${key}`).not.toBe("");
      }
    }
  });

  it("keeps identical ICU placeholder variables across locales", () => {
    const enLeaves = new Map(leafEntries(en as unknown as Tree));
    const viLeaves = new Map(leafEntries(vi as unknown as Tree));

    for (const [key, enVal] of enLeaves) {
      const viVal = viLeaves.get(key) ?? "";
      const enVars = [...icuPlaceholders(enVal).keys()].sort();
      const viVars = [...icuPlaceholders(viVal).keys()].sort();
      expect(viVars, `ICU placeholders differ for ${key}`).toEqual(enVars);
    }
  });

  it("compiles and formats every ICU message without syntax errors", () => {
    for (const [locale, tree] of [
      ["en", en],
      ["vi", vi],
    ] as const) {
      const t = createTranslator({ locale, messages: tree });
      for (const [key, value] of leafEntries(tree as unknown as Tree)) {
        const params: Record<string, string | number> = {};
        for (const [name, kind] of icuPlaceholders(value)) {
          params[name] = kind === "number" ? 2 : "sample";
        }
        const formatted = t(key as never, params as never);
        expect(typeof formatted, `${locale}:${key}`).toBe("string");
      }
    }
  });
});
