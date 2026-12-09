import { z } from "zod";

import type { Role } from "./types";
import { ALL_ROLES } from "./components/labels";

type UserValidation = (
  key:
    | "emailRequired"
    | "emailInvalid"
    | "passwordMin"
    | "passwordMax"
    | "roleRequired"
    | "employeeInvalid",
) => string;

export function userCreateSchema(t: UserValidation) {
  return z.object({
    email: z.string().trim().toLowerCase().min(1, t("emailRequired")).email(t("emailInvalid")),
    password: z.string().min(10, t("passwordMin")).max(128, t("passwordMax")),
    role: z.enum(ALL_ROLES as [Role, ...Role[]], { message: t("roleRequired") }),
    employee_id: z.string().uuid(t("employeeInvalid")).nullish(),
  });
}

export type UserCreateValues = z.infer<ReturnType<typeof userCreateSchema>>;

export function userEditSchema(t: UserValidation) {
  return z.object({
    email: z.string().trim().toLowerCase().min(1, t("emailRequired")).email(t("emailInvalid")),
    role: z.enum(ALL_ROLES as [Role, ...Role[]], { message: t("roleRequired") }),
    employee_id: z.string().uuid(t("employeeInvalid")).nullish(),
  });
}

export type UserEditValues = z.infer<ReturnType<typeof userEditSchema>>;

export function resetPasswordSchema(t: (key: "passwordMin" | "passwordMax") => string) {
  return z.object({
    new_password: z.string().min(10, t("passwordMin")).max(128, t("passwordMax")),
  });
}

export type ResetPasswordValues = z.infer<ReturnType<typeof resetPasswordSchema>>;
