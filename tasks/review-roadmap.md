# WorkPulse — Lộ trình Review & Prompt Handoff

Dùng file này để tiếp tục review dự án WorkPulse từng phần trong conversation mới mà không cần mang lại toàn bộ lịch sử chat cũ. Cập nhật trạng thái bảng tiến độ sau mỗi phần hoàn tất.

## Cấu hình nhanh (AI Flags)

```yaml
AUTO_UI_TEST: true
```

- `AUTO_UI_TEST: true`: AI **tự động test giao diện trực tiếp** (khởi chạy `dev-api` `:8000` + `dev-web` `:3000` trong WSL, chạy Playwright E2E liên quan và/hoặc chụp screenshot Light/Dark, EN/VI, Desktop 1440px & Mobile 375px rồi kiểm tra bằng `read_file`, sau đó tắt dev servers bằng `fuser -k 8000/tcp 3000/tcp`) **mà không cần hỏi lại** — áp dụng cả trong bước **Validate** (với các phần có UI) lẫn sau khi sửa xong. Vẫn **không được tự ý sửa code hoặc chuyển phần** khi user chưa đồng ý.
- `AUTO_UI_TEST: false`: Không tự chạy test UI trực tiếp; chỉ chạy khi user yêu cầu hoặc chọn phương án đó.

## 1. Quy trình làm việc (AI Review Protocol)

- Trả lời bằng **tiếng Việt**, ngắn gọn, luôn kèm clickable links (`file:///...`) tới file/dòng liên quan.
- Mỗi lần chỉ làm **1 phần** theo thứ tự:
  1. **Giải thích**: mục đích tính năng, kiến trúc & luồng code (Backend domain → policy → repo → router → event/worker → Frontend feature/UI), các quyết định thiết kế chính (ADR/spec).
  2. **Validate**: đối chiếu code với spec (`.ai/features/*.md`), quy tắc trong `AGENTS.md`, bảo mật/tenant isolation (`.ai/security.md`), i18n (`en` + `vi`), chuẩn UI (`.kilo/skills/workpulse-ui/SKILL.md`), và độ phủ test. Nếu `AUTO_UI_TEST: true` và phần đang review có UI, tự động chạy test UI trực tiếp (theo mục 2) trước khi báo cáo phát hiện. Phân loại phát hiện theo 3 mức:
     - 🔴 **Nghiêm trọng**: bug logic/contract, lỗi bảo mật/RBAC/tenant isolation, hỏng UI rõ rệt.
     - 🟡 **Nên sửa**: edge case, lệch chuẩn `workpulse-ui`, thiếu test, i18n/copy thiếu nhất quán, hiệu năng.
     - 🟢 **Điểm tốt**: điểm thiết kế/cài đặt chuẩn đáng giữ.
  3. **Chờ user quyết định**: liệt kê các lựa chọn cụ thể (sửa toàn bộ / chỉ sửa mục chọn / test UI trực tiếp (khi `AUTO_UI_TEST: false`) / bỏ qua sang phần tiếp theo). **Không tự ý sửa code hoặc chuyển phần khi user chưa đồng ý.**
- Khi user yêu cầu sửa:
  - Sửa gọn đúng phạm vi, thêm/cập nhật test trên các bề mặt bị ảnh hưởng, chạy `make gen-api` nếu thay đổi API schema/route, cập nhật `.ai/features/<feature>.md`, `tasks/TODO.md`, và trạng thái trong `tasks/review-roadmap.md`. Nếu `AUTO_UI_TEST: true` và phần sửa có ảnh hưởng UI, tự động chạy lại test UI trực tiếp + kiểm tra screenshot trước khi báo hoàn tất mà không cần hỏi lại.
  - **Không tự `git commit`** trừ khi user yêu cầu rõ.
  - Mọi thao tác review/sửa UI ở `apps/web/` phải đọc `.kilo/skills/workpulse-ui/SKILL.md` trước (theo `AGENTS.md` rule 15).

## 2. Lưu ý môi trường & kỹ thuật (đã xác minh)

- **Windows + WSL**: Repo nằm tại `e:\Documents\Projects\work-pulse` (`/mnt/e/Documents/Projects/work-pulse` trong WSL). Python venv (`apps/api/.venv/bin/python`), `node_modules` (Linux symlinks), `make`, Docker và Playwright đều chạy trong **WSL** (`wsl bash -lc "cd /mnt/e/Documents/Projects/work-pulse && ..."`).
- **Hai file `.env`**: root `.env` (Docker Compose) và `apps/api/.env` (API + workers) — giữ credentials Postgres/ClickHouse/MinIO đồng bộ.
- **Kiểm tra UI / trình duyệt**: Máy user dùng **Vivaldi** (không cài Google Chrome), nên subagent Chrome DevTools mặc định không kết nối được. **Playwright Chromium + OS deps đã cài sẵn trong WSL** — khi `AUTO_UI_TEST: true` hoặc khi user yêu cầu test giao diện trực tiếp, chạy `dev-api` (`:8000`) + `dev-web` (`:3000`) trong WSL, chạy `pnpm exec playwright test ...` và/hoặc script Playwright chụp screenshot (Light/Dark, EN/VI, Desktop 1440px & Mobile 375px) rồi xem ảnh bằng `read_file`.
- **Hiệu năng & mẹo WSL `/mnt/e`**:
  - Vitest: chạy các suite mục tiêu với `--pool=vmThreads` thay vì chạy toàn bộ pool `forks` để tránh timeout trên NTFS.
  - Typecheck (`tsc --noEmit`): xóa `apps/web/.next/dev` trước nếu `next dev` vừa chạy để tránh lỗi tạm ở `.next/dev/types/routes.d.ts`.
  - Dừng dev servers: dùng `fuser -k 8000/tcp 3000/tcp` (không dùng `pkill -f 'next dev'` trong `bash -lc` vì có thể tự kill subshell).
- **Tài khoản seed dev** (`database/postgres/seeds/003_users.sql`, mật khẩu chung `workpulse-dev`): `admin@workpulse.test`, `hr@workpulse.test`, `manager@workpulse.test`, `finance@workpulse.test`, `worker@workpulse.test`.
- **Trạng thái hiện tại (2026-12-07)**: Cả hai dev server (`:8000`, `:3000`) đã tắt. Các thay đổi đã verify của Phần 0–3 đang ở trong working tree (chưa commit).

## 3. Lộ trình 17 phần (Checklist & Bản đồ mã nguồn)

| Phần | Chủ đề | Trạng thái | Spec / Mã nguồn chính |
| --- | --- | --- | --- |
| 0 | Setup & dev environment | ✅ Hoàn tất | `Makefile`, `scripts/dev.sh`, `docker-compose.yml`, `.gitattributes`, `AGENTS.md` |
| 1 | Identity & Access | ✅ Hoàn tất | `.ai/features/identity-access.md`, `apps/api/app/domains/identity/`, `apps/web/features/{auth,users}/`, `apps/web/proxy.ts` |
| 2 | App shell & i18n | ✅ Hoàn tất | `.ai/features/{app-shell,i18n}.md`, `apps/web/features/shell/`, `apps/web/i18n/`, `apps/web/messages/{en,vi}/`, `apps/web/components/` |
| 3 | Organizations | ✅ Hoàn tất | `.ai/features/organizations.md`, `apps/api/app/domains/organizations/`, `apps/web/features/organizations/` |
| 4 | Employees + Documents | ✅ Hoàn tất | `.ai/features/{employees,employee-documents}.md`, `apps/api/app/domains/{employees,documents}/`, `apps/web/features/{employees,documents}/` |
| 5 | Attendance | ✅ Hoàn tất | `.ai/features/attendance.md`, `apps/api/app/domains/attendance/`, `apps/web/features/attendance/` |
| 6 | Realtime Command Center | ⏭️ **Tiếp theo** | `.ai/features/{realtime-command-center,realtime-consumer}.md`, `apps/api/app/domains/realtime/`, `workers/realtime/`, `apps/web/features/realtime/` |
| 7 | Leave | ⬜ Chưa review | `.ai/features/leave.md`, `apps/api/app/domains/leave/`, `apps/web/features/leave/` |
| 8 | Overtime | ⬜ Chưa review | `.ai/features/overtime.md`, `apps/api/app/domains/overtime/`, `apps/web/features/overtime/` *(backlog `TODO.md`: `useOvertimeDirectory` hiện đọc 1 trang 100 NV)* |
| 9 | Notifications + Inbox | ⬜ Chưa review | `.ai/features/{notifications,notification-inbox}.md`, `apps/api/app/domains/notifications/`, `workers/notifications/`, `apps/web/features/notifications/` |
| 10 | Payroll | ⬜ Chưa review | `.ai/features/payroll.md`, `apps/api/app/domains/payroll/`, `workers/payroll/`, `apps/web/features/payroll/` |
| 11 | Recruitment | ⬜ Chưa review | `.ai/features/recruitment.md`, `apps/api/app/domains/recruitment/`, `apps/web/features/recruitment/` |
| 12 | Performance | ⬜ Chưa review | `.ai/features/performance.md`, `apps/api/app/domains/performance/`, `apps/web/features/performance/` |
| 13 | Dashboard | ⬜ Chưa review | `apps/web/features/dashboard/`, `apps/web/app/(dashboard)/dashboard/` *(đã redesign 2026-11-04)* |
| 14 | Reports + CDC | ⬜ Chưa review | `.ai/features/{analytics-reports,change-data-capture}.md`, `apps/api/app/domains/reports/`, `workers/cdc_sink/`, `apps/web/features/reports/`, `ops/cdc/` *(backlog `TODO.md`: flake ClickHouse 503 ở `reports.spec.ts`)* |
| 15 | Event backbone (Outbox → Kafka → workers) | ⬜ Chưa review | `.ai/features/outbox-relay.md`, `contracts/events/`, `workers/relay/`, `workers/*` |
| 16 | Ops (Observability, Reliability, Deploy/CI) | ⬜ Chưa review | `.ai/features/{observability,reliability,deployment}.md`, `ops/{observability,deploy}/`, `.github/workflows/ci.yml`, `tests/performance/` |

## 4. Tóm tắt nhanh các phần đã hoàn tất

- **Phần 0 — Setup & dev environment**: Thêm `.gitattributes` ép `*.sh text eol=lf` và khôi phục LF cho toàn bộ 10 file `.sh`; cập nhật `AGENTS.md` (ghi rõ WSL + 2 file `.env` + MinIO/CDC trong `make dev`) và dọn comment cũ trong `scripts/dev.sh`.
- **Phần 1 — Identity & Access**: Chặn hạ quyền admin/super_admin cuối cùng (`409 last_admin`); chuẩn hóa email (`strip().lower()`) kèm migration `0021_identity_hardening.py` (`ck_users_email_normalized` + partial unique index `uq_users_tenant_employee`); thêm dummy argon2id verify chống timing leak; giới hạn mật khẩu 10–128 ký tự và regenerate OpenAPI + `@workpulse/api-client`; sửa `AuthGate` chỉ logout khi `401` (lỗi mạng/5xx hiện Alert + Retry) và `useCurrentUser` (`retry: false`); mở rộng `proxy.ts` phủ đủ 13 route `(dashboard)`; thêm dialog tự đổi mật khẩu (`ChangePasswordDialog`) trong `UserMenu` (en + vi); sửa alignment `items-start` ở `UserFormDialog` và bỏ duplicate/untranslated toast ở `use-users.ts`. Đã verify toàn bộ: API 95/95 pytest + ruff/pyright, Web tsc/eslint/Vitest, Playwright E2E 8/8, và kiểm tra screenshot Light/Dark + EN/VI + Desktop/Mobile.
- **Phần 2 — App shell & i18n**: Sửa `sidebar.tsx` (`overflow-x-hidden` để cuộn dọc được ở icon rail trên màn hình thấp, `pointer-events-none` cho `SidebarGroupLabel` khi thu gọn để không đè `Dashboard`, nâng `z-40`, `type="button"` cho `SidebarRail`, `aria-hidden` + chuẩn focus ring `ring-[3px] ring-ring/50`, bỏ default prop tiếng Anh); sửa `button.tsx` (`destructive` dùng `text-destructive-foreground` đạt AA+/AAA ở Dark mode và giữ hiệu ứng hover); sửa `AppSidebar.tsx` (`sr-only` giữ accessible name `WorkPulse` khi thu gọn, `pe-14` trên mobile tránh nút `X`, thêm nút tìm kiếm Command Palette trong mobile sheet); chuẩn hóa `command.tsx`, `CommandPalette.tsx` (`size="default"`, guard `!altKey && !shiftKey`), `dialog.tsx` (`size-11`), `sheet.tsx`, `tooltip.tsx` (hoist 1 `TooltipProvider` lên `providers.tsx`), `board-counts.tsx` (`font-mono`); thêm preload `vietnamese` ở `app/layout.tsx`, English runtime fallback ở `i18n/{messages,request}.ts`, `isLocaleCookieSecure()` theo `SESSION_COOKIE_SECURE` ở `i18n/{config,actions}.ts`, `toast.error` ở `LocaleSwitcher`, `generateMetadata()` ở `settings/organization/layout.tsx`, và làm mới copy `home.json` + `app/page.tsx` (`ThemeToggle`). Đã verify: `tsc --noEmit`, `eslint .` (0 lỗi), Vitest mục tiêu (23 files / 156 tests pass), Playwright E2E `shell-navigation.spec.ts` (6/6 pass), và kiểm tra screenshot trực tiếp Light/Dark + EN/VI + 1280×640 + 375×812.
- **Phần 3 — Organizations**: Backend chuẩn hóa & trim/chặn chuỗi toàn khoảng trắng ở `schemas.py` (`description`/`address`/`reason` rỗng → `null`); bắt `IntegrityError` theo tên constraint ở cả `add()` và `update()` trong `repositories/organizations.py` kèm giới hạn độ sâu `_MAX_ANCESTOR_DEPTH = 100` cho CTE `ancestor_ids`; bỏ qua no-op `update()` không ghi audit rác và bổ sung `description`/`address` vào audit `create()` ở `service.py`; cập nhật seed `001_organizations.sql` (`WorkPulse Group`, bỏ comment cũ). Frontend thêm `roles.ts` (`ORGANIZATION_MANAGE_ROLES`) ẩn nút tạo và cột `Actions` với role chỉ đọc; dịch đầy đủ lỗi API sang `en`/`vi` (gồm `department_archived_in_use`, `position_not_found`, `location_not_found`, `validation_error`) không còn trả `error.message` thô; thêm tìm kiếm debounced (`q`), phân trang (`page_size: 20`), phản hồi bật/tắt `Include archived` (`variant="secondary"` + `Check`), tra cứu tên phòng ban cha kể cả khi đã lưu trữ; reset form dialog khi mở lại, `enabled: open` cho `parentsQuery`, `font-mono` + `hint` tooltip cho `timezone`, và `min-h-11` trên mobile cho `OrganizationNav`. Đã verify: Backend 117/117 pytest + `ruff` + `pyright` (0 lỗi), Frontend `tsc --noEmit` + `eslint .` (0 lỗi) + Vitest (4 files / 34 tests pass), Playwright E2E `organizations.spec.ts` (3/3 pass), và kiểm tra screenshot trực tiếp Light/Dark + EN/VI + Desktop/Mobile + Admin/Worker (xác nhận Dialog Dark mode đục rõ `opacity: 1`).
- **Phần 4 — Employees + Documents**: Backend chuẩn hóa/trim/chặn chuỗi toàn khoảng trắng và chuẩn hóa + kiểm tra định dạng email ở `employees/schemas.py` & `documents/schemas.py`; bỏ qua no-op `update()` không ghi audit/event rác ở `employees/service.py` & `documents/service.py`; sắp xếp lịch sử công tác cùng ngày (`effective_to IS NULL DESC, id DESC`) ở `repositories/employees.py` & `EmploymentHistory.tsx`. Frontend sửa RBAC trên `EmployeeDetailCard.tsx` (ẩn Edit/Transfer/Terminate và dialog với `manager`), sửa lookup tên quản lý qua `useEmployeeDirectory` + `/employees/me` (hiển thị text thường cho `manager` tránh link 404), dịch nút quay lại (`t("title")`), bổ sung `Avatar`/`rounded-md`/`aria-hidden`/nút Retry; dịch đầy đủ lỗi API (`validationError`, bỏ `error.message` thô ở `use-employees.ts` & `documents/labels.ts`), sửa `TerminateDialog` map `employment_period_overlap` vào `effective_date`, invalidate `employeeDirectoryQueryKey`, reset 3 dialog khi mở lại và chỉ fetch picker khi mở, `items-start` + `max-h-[85vh] overflow-y-auto`; `EmployeesTable.tsx` tra cứu được nhãn org đã lưu trữ, ẩn bộ lọc Manager với `manager`, nút phân trang `min-h-11 sm:min-h-7`; Documents kiểm tra `file.name.length <= 255`, thêm `title` cho filename, khóa nút Download khi đang tải, và thêm `hideHeader` cho `MyDocuments` trên `/profile`. Đã verify: Backend `ruff check`/`format` + `pyright` (0 lỗi) + 311/311 pytest, Frontend `tsc --noEmit` + `eslint .` (0 lỗi) + Vitest (20 files / 113 tests pass), Playwright E2E (`employees.spec.ts` + `documents.spec.ts`, 3/3 pass), và kiểm tra screenshot trực tiếp Light/Dark + EN/VI + Desktop/Mobile + Admin/Manager/Worker.
- **Phần 5 — Attendance**: Backend chuẩn hóa/trim tên ca & ghi chú (`CheckInRequest`/`CheckOutRequest`/`ShiftCreate`/`ShiftUpdate`), giới hạn `grace_minutes` (`0..1440`) và chạy `make gen-api` cập nhật OpenAPI + `@workpulse/api-client`; clamp `duration_minutes >= 0` ở `check_out()`, dùng `timezones.get(record.employee_id, "UTC")` an toàn ở `board_detail()`, bỏ qua no-op `ShiftService.update()` khi giá trị không đổi (tránh audit rác) và cập nhật comment Phase 3 outbox ở `__init__.py`/`events.py`. Frontend bổ sung `<Select>` chọn địa điểm (`location_id`) vào `ShiftFormDialog`, validate `end_time > start_time`, reset dialog khi mở/đóng, `items-start`, `max-h-[85vh] overflow-y-auto`, ẩn `Retry` khi `403`, invalidate bảng quân số sau khi tạo/sửa ca; đổi logic lấy `openRecord` ở `AttendanceBoard.tsx` sang truy vấn bản ghi của chính mình (`employee_id: meId, page: 1, page_size: 5`, không khóa theo ngày xem để hoạt động qua nửa đêm/lệch múi giờ và không bắn thừa khi `employee_id` null); thay ô text lọc UUID ở `AttendanceRecordsTable.tsx` bằng `<Select>` nhân viên từ `directory` và ẩn với `employee`/`finance`; dịch đầy đủ `employee_on_leave`, `attendance_record_not_found`, `validation_error` và sửa `errorMessage()` không rò `error.message` tiếng Anh thô ở toast; invalidate `records` khi gặp `409 attendance_already_checked_in`; tuân thủ `workpulse-ui` (`dayjs` thay `new Date`, bỏ raw ISO `title`, `font-mono` cho dữ liệu số/giờ, `aria-hidden="true"`, roving `tabIndex` + phím mũi tên cho `radiogroup` ở `CheckInPanel`, xóa dead code `checkOutFormSchema`); sửa copy tiếng Việt (`0 phút`, `Mở trung tâm chỉ huy`, `absentHint`). Đã verify: Backend `ruff check`/`format` + `pyright` (0 lỗi) + 155/155 pytest (unit + contract + OpenAPI drift + integration + outbox), Frontend `tsc --noEmit` + `eslint .` (0 lỗi) + Vitest (7 files / 44 tests pass cho `attendance` + `dashboard`), Playwright E2E `attendance.spec.ts` (1/1 pass), và kiểm tra screenshot trực tiếp Light/Dark + EN/VI + Desktop/Mobile + Admin/Manager/Worker.

## 5. Mẫu prompt cho conversation mới

Copy prompt dưới đây để bắt đầu Phần 2 trong conversation mới (thay tên phần nếu nhảy sang phần khác):

```text
Đọc AGENTS.md và tasks/review-roadmap.md rồi bắt đầu review Phần 6 — Realtime Command Center theo đúng quy trình trong file. Giải thích kiến trúc, luồng code, UI và validate lỗi (🔴/🟡/🟢), sau đó dừng lại chờ tôi quyết định.
```

> **Gợi ý:** Sau khi hoàn tất mỗi phần trong conversation mới, nhắc AI cập nhật lại bảng tiến độ và mục tóm tắt trong `tasks/review-roadmap.md` để lần chuyển session sau luôn khớp trạng thái mới nhất.
