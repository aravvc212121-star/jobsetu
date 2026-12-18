import { registerHooks } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

const SRC_ROOT = path.resolve(import.meta.dirname, "..", "src");

registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier.startsWith("@/")) {
      const rel = specifier.slice(2);
      const targetTs = path.join(SRC_ROOT, `${rel}.ts`);
      return nextResolve(pathToFileURL(targetTs).href, context);
    }
    return nextResolve(specifier, context);
  },
});
