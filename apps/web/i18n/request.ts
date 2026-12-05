import { cookies } from "next/headers";
import { IntlErrorCode } from "next-intl";
import { getRequestConfig } from "next-intl/server";

import { DEFAULT_LOCALE, LOCALE_COOKIE, resolveLocale } from "./config";
import { lookupMessage, messagesFor } from "./messages";

/**
 * Request-scoped next-intl config. The locale comes from the `wp_locale`
 * cookie; an unknown/absent value falls back to English. Returning `locale`
 * explicitly is required for the no-routing (cookie) setup.
 */
export default getRequestConfig(async () => {
  const cookieStore = await cookies();
  const locale = resolveLocale(cookieStore.get(LOCALE_COOKIE)?.value);

  return {
    locale,
    messages: messagesFor(locale),
    onError(error) {
      if (process.env.NODE_ENV !== "production") {
        console.error(error);
      }
    },
    getMessageFallback({ namespace, key, error }) {
      const path = [namespace, key].filter((part) => part != null).join(".");
      if (process.env.NODE_ENV === "production" && error.code === IntlErrorCode.MISSING_MESSAGE) {
        return lookupMessage(messagesFor(DEFAULT_LOCALE), namespace, key) ?? path;
      }
      return path;
    },
  };
});
