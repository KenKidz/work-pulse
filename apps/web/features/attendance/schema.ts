/**
 * Form schemas for the attendance feature (react-hook-form + zod).
 * The server stays the authority — these mirror the pinned API contract
 * (`.ai/features/attendance.md`): server time only (Decision #3), so no
 * timestamp field exists anywhere in the forms. Notes are 1..500 when present;
 * a blank note is the same as no note.
 */

import { z } from "zod";

type NoteValidation = (key: "noteMin" | "noteMax") => string;

/** Sentinel for the "default for all locations" option (`location_id: null`). */
export const DEFAULT_LOCATION = "__default__";

export function checkInFormSchema(t: NoteValidation) {
  return z.object({
    work_mode: z.enum(["onsite", "remote"]),
    check_in_note: z.string().min(1, t("noteMin")).max(500, t("noteMax")).nullish(),
  });
}

export type CheckInFormValues = z.infer<ReturnType<typeof checkInFormSchema>>;

type ShiftValidation = (
  key:
    | "nameRequired"
    | "nameTooLong"
    | "startTimeFormat"
    | "endTimeFormat"
    | "graceInteger"
    | "graceNonNegative"
    | "graceMax"
    | "endAfterStart",
) => string;

const HH_MM = /^([01]\d|2[0-3]):[0-5]\d$/;

export function shiftFormSchema(t: ShiftValidation) {
  return z
    .object({
      name: z.string().trim().min(1, t("nameRequired")).max(200, t("nameTooLong")),
      start_time: z.string().regex(HH_MM, t("startTimeFormat")),
      end_time: z.string().regex(HH_MM, t("endTimeFormat")),
      grace_minutes: z.coerce
        .number()
        .int(t("graceInteger"))
        .min(0, t("graceNonNegative"))
        .max(1440, t("graceMax")),
      location_id: z.string(),
    })
    .refine((values) => values.end_time > values.start_time, {
      path: ["end_time"],
      message: t("endAfterStart"),
    });
}

export type ShiftFormValues = z.infer<ReturnType<typeof shiftFormSchema>>;
