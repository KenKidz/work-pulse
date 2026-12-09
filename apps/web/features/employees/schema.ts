import { z } from "zod";

type EmployeeValidation = (
  key:
    | "firstNameRequired"
    | "firstNameTooLong"
    | "lastNameRequired"
    | "lastNameTooLong"
    | "emailRequired"
    | "emailInvalid"
    | "phoneTooLong"
    | "departmentRequired"
    | "positionRequired"
    | "locationRequired"
    | "managerInvalid"
    | "hireDateRequired",
) => string;

export function employeeProfileSchema(t: EmployeeValidation) {
  return z.object({
    first_name: z.string().min(1, t("firstNameRequired")).max(200, t("firstNameTooLong")),
    last_name: z.string().min(1, t("lastNameRequired")).max(200, t("lastNameTooLong")),
    email: z.string().min(1, t("emailRequired")).email(t("emailInvalid")),
    phone: z.string().max(50, t("phoneTooLong")).nullish(),
  });
}

export type EmployeeProfileValues = z.infer<ReturnType<typeof employeeProfileSchema>>;

export function employeeCreateSchema(t: EmployeeValidation) {
  return employeeProfileSchema(t).extend({
    department_id: z.string().uuid(t("departmentRequired")),
    position_id: z.string().uuid(t("positionRequired")),
    location_id: z.string().uuid(t("locationRequired")),
    manager_id: z.string().uuid(t("managerInvalid")).nullish(),
    employment_type: z.enum(["full_time", "part_time", "contract", "intern"]),
    hired_at: z.string().min(1, t("hireDateRequired")),
  });
}

export type EmployeeCreateValues = z.infer<ReturnType<typeof employeeCreateSchema>>;

type TransferValidation = (
  key: "departmentRequired" | "effectiveRequired" | "reasonTooLong",
) => string;

export function transferFormSchema(t: TransferValidation) {
  return z.object({
    department_id: z.string().uuid(t("departmentRequired")),
    position_id: z.string(),
    location_id: z.string(),
    manager_id: z.string(),
    effective_from: z.string().min(1, t("effectiveRequired")),
    reason: z.string().max(500, t("reasonTooLong")).nullish(),
  });
}

export const TRANSFER_KEEP = "keep";
export const TRANSFER_NO_MANAGER = "none";

export type TransferFormValues = z.infer<ReturnType<typeof transferFormSchema>>;

type TerminationValidation = (
  key: "effectiveRequired" | "reasonRequired" | "reasonTooLong",
) => string;

export function terminationFormSchema(t: TerminationValidation) {
  return z.object({
    effective_date: z.string().min(1, t("effectiveRequired")),
    reason: z.string().min(1, t("reasonRequired")).max(500, t("reasonTooLong")),
  });
}

export type TerminationFormValues = z.infer<ReturnType<typeof terminationFormSchema>>;
