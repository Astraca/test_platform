/** OpenAPI content detection, validation, and formatting utilities. */

import YAML from "yaml";

export type OpenApiLang = "json" | "yaml";

export function detectType(filename: string, content?: string): OpenApiLang {
  if (/\.ya?ml$/i.test(filename)) return "yaml";
  if (/\.json$/i.test(filename)) return "json";
  if (content && content.trim().startsWith("{")) return "json";
  return "yaml";
}

export function validateText(content: string, type: OpenApiLang): { valid: boolean; error?: string } {
  if (!content.trim()) return { valid: false, error: "内容为空" };
  try {
    if (type === "json") JSON.parse(content);
    else YAML.parse(content);
    return { valid: true };
  } catch (e) {
    return { valid: false, error: (e as Error).message };
  }
}

export function formatText(content: string, type: OpenApiLang): string {
  if (!content.trim()) return content;
  if (type === "json") {
    return JSON.stringify(JSON.parse(content), null, 2);
  }
  const doc = YAML.parseDocument(content);
  return doc.toString({ indent: 2, lineWidth: 0 });
}
