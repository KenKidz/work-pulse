import type {
  AttendanceReport,
  HeadcountReport,
  LeaveReport,
  OvertimeReport,
  ReportDimension,
} from "@workpulse/api-client/index.schemas";

export type {
  AttendanceReport,
  AttendanceReportRow,
  GetAttendanceReportParams,
  GetHeadcountReportParams,
  GetLeaveReportParams,
  GetOvertimeReportParams,
  HeadcountReport,
  HeadcountReportRow,
  LeaveReport,
  LeaveReportRow,
  OvertimeReport,
  OvertimeReportRow,
  ReportDimension,
  ReportGroup,
  ReportInterval,
} from "@workpulse/api-client/index.schemas";

export type ReportKind = "overtime" | "attendance" | "leave" | "headcount";

export const REPORT_KINDS: readonly ReportKind[] = ["overtime", "attendance", "leave", "headcount"];

export const REPORT_DIMENSIONS: readonly ReportDimension[] = [
  "department",
  "location",
  "position",
  "seniority",
];

export const LEAVE_REPORT_DIMENSIONS: readonly ReportDimension[] = [
  ...REPORT_DIMENSIONS,
  "leave_type",
];

export type ReportFiltersState = {
  from: string;
  to: string;
  interval: "day" | "week" | "month" | "total";
  groupBy: ReportDimension[];
  departmentId?: string;
  locationId?: string;
  positionId?: string;
};

export type ReportParams = {
  from: string;
  to: string;
  group_by: string;
  interval: "day" | "week" | "month" | "total";
  department_id?: string;
  location_id?: string;
  position_id?: string;
};

export type ReportPayload = OvertimeReport | AttendanceReport | LeaveReport | HeadcountReport;
