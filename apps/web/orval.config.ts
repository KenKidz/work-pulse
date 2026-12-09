import { defineConfig } from "orval";

export default defineConfig({
  workpulse: {
    input: "../../contracts/openapi/openapi.json",
    output: {
      target: "../../packages/api-client/src/index.ts",
      client: "react-query",
      httpClient: "fetch",
      mode: "tags",
      clean: ["!**/mutator/**"],
      formatter: "prettier",
      override: {
        mutator: {
          path: "../../packages/api-client/src/mutator/custom-fetch.ts",
          name: "customFetch",
        },
      },
    },
  },
});
