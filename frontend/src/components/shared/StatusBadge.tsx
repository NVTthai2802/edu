import { Badge } from "@/components/ui/badge";

const STATUS_MAP: Record<
  string,
  { label: string; tone: "neutral" | "primary" | "success" | "warning" | "danger" }
> = {
  active: { label: "Đang hoạt động", tone: "success" },
  inactive: { label: "Ngừng hoạt động", tone: "neutral" },
  present: { label: "Có mặt", tone: "success" },
  late: { label: "Đi muộn", tone: "warning" },
  absent_excused: { label: "Nghỉ có phép", tone: "primary" },
  absent_unexcused: { label: "Vắng không phép", tone: "danger" },
  pending: { label: "Chờ duyệt", tone: "warning" },
  pending_review: { label: "Chờ tổ trưởng duyệt", tone: "warning" },
  approved: { label: "Đã duyệt", tone: "success" },
  published: { label: "Đã xuất bản", tone: "success" },
  draft: { label: "Bản nháp", tone: "neutral" },
  fulfilled: { label: "Đã giao", tone: "success" },
  cancelled: { label: "Đã hủy", tone: "danger" },
  rejected: { label: "Từ chối", tone: "danger" },
  T: { label: "Hoàn thành tốt (T)", tone: "success" },
  H: { label: "Hoàn thành (H)", tone: "primary" },
  C: { label: "Chưa hoàn thành (C)", tone: "danger" },
  open: { label: "Mới tiếp nhận", tone: "warning" },
  closed: { label: "Đã đóng", tone: "neutral" },
  in_progress: { label: "Đang xử lý", tone: "primary" },
  resolved: { label: "Đã giải quyết", tone: "success" },
  submitted: { label: "Mới nộp hồ sơ", tone: "warning" },
  exam_scheduled: { label: "Đã xếp phòng thi", tone: "primary" },
  passed: { label: "Trúng tuyển", tone: "success" },
  enrolled: { label: "Đã nhập học", tone: "primary" },
  leave: { label: "Nghỉ phép", tone: "primary" },
  absent: { label: "Vắng mặt", tone: "danger" },
};

export function StatusBadge({ status }: { status: string }) {
  const mapped = STATUS_MAP[status] || { label: status, tone: "neutral" as const };
  return <Badge tone={mapped.tone}>{mapped.label}</Badge>;
}
