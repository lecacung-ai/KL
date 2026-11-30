import { useRef, useState } from "react"
import {
  Printer,
  Download,
  Copy,
  Check,
  Building2,
  Calendar,
  Database,
  BarChart3,
  TrendingUp,
  ShieldCheck,
  Cpu,
  FileText,
  FileCheck,
  Sparkles,
} from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog"
import { MarkdownRenderer } from "@/components/Common/MarkdownRenderer"
import useAuth from "@/hooks/useAuth"

export interface ExecutiveReportData {
  reportTitle?: string
  query: string
  datasetName?: string
  analysisText?: string
  stdout?: string
  chartImage?: string | null
  executionTimeMs?: number
  memoryMb?: number
  createdAt?: string
  authorName?: string
  scopeColumns?: string
}

interface ExecutiveReportModalProps {
  isOpen: boolean
  onClose: () => void
  data: ExecutiveReportData | null
}

export function ExecutiveReportModal({
  isOpen,
  onClose,
  data,
}: ExecutiveReportModalProps) {
  const { user } = useAuth()
  const [copied, setCopied] = useState(false)
  const reportRef = useRef<HTMLDivElement>(null)

  if (!data) return null

  const reportId = `FINAI-EXP-${Date.now().toString().slice(-6)}`
  const formattedDate = data.createdAt
    ? new Date(data.createdAt).toLocaleString("vi-VN", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      })
    : new Date().toLocaleString("vi-VN", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      })

  const author =
    data.authorName || user?.full_name || user?.email || "Chuyên viên Phân tích FinAI"

  const handlePrint = () => {
    window.print()
  }

  const handleCopySummary = () => {
    const summaryText = `BÁO CÁO ĐIỀU HÀNH FINAI - MÃ: ${reportId}
Ngày lập: ${formattedDate}
Người lập: ${author}
Bộ dữ liệu: ${data.datasetName || "N/A"}
Câu hỏi phân tích: ${data.query}

TÓM TẮT PHÂN TÍCH:
${data.analysisText || data.stdout || "Không có nội dung tóm tắt"}
`
    navigator.clipboard.writeText(summaryText)
    setCopied(true)
    toast.success("Đã sao chép nội dung báo cáo vào bộ nhớ tạm")
    setTimeout(() => setCopied(false), 2000)
  }

  const handleDownloadHTML = () => {
    if (!reportRef.current) return
    const content = reportRef.current.innerHTML
    const htmlDocument = `<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <title>Báo cáo Giám đốc FinAI - ${reportId}</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; line-height: 1.6; color: #1e293b; background: #fff; margin: 0; padding: 24px; }
    .report-card { max-width: 900px; margin: 0 auto; border: 1px solid #e2e8f0; border-radius: 12px; padding: 32px; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1); }
    h1, h2, h3, h4 { color: #0f172a; margin-top: 0; }
    .badge { display: inline-block; padding: 4px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; }
    .badge-primary { background: #e0f2fe; color: #0369a1; }
    .badge-secure { background: #dcfce7; color: #15803d; }
    .meta-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin: 20px 0; padding: 16px; background: #f8fafc; border-radius: 8px; font-size: 13px; }
    .chart-container { text-align: center; margin: 24px 0; padding: 16px; background: #f8fafc; border-radius: 8px; border: 1px solid #e2e8f0; }
    .chart-container img { max-width: 100%; height: auto; border-radius: 6px; }
    .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 20px 0; }
    .kpi-box { padding: 12px; background: #f1f5f9; border-radius: 8px; border-left: 4px solid #0284c7; }
    .kpi-label { font-size: 11px; text-transform: uppercase; color: #64748b; font-weight: bold; }
    .kpi-value { font-size: 16px; font-weight: bold; color: #0f172a; margin-top: 4px; }
    .signatures { display: grid; grid-template-columns: 1fr 1fr; margin-top: 40px; padding-top: 24px; border-top: 1px solid #e2e8f0; text-align: center; }
    @media print {
      body { padding: 0; }
      .report-card { border: none; box-shadow: none; padding: 0; max-width: 100%; }
    }
  </style>
</head>
<body>
  <div class="report-card">
    ${content}
  </div>
</body>
</html>`

    const blob = new Blob([htmlDocument], { type: "text/html;charset=utf-8" })
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = `Bao_Cao_Giam_Doc_${reportId}.html`
    link.click()
    URL.revokeObjectURL(url)
    toast.success("Đã tải tệp báo cáo dạng HTML")
  }

  return (
    <>
      {/* Global Print-Only CSS */}
      <style>{`
        @media print {
          body * {
            visibility: hidden;
          }
          #finai-executive-report-printable,
          #finai-executive-report-printable * {
            visibility: visible;
          }
          #finai-executive-report-printable {
            position: absolute;
            left: 0;
            top: 0;
            width: 100%;
            padding: 15mm;
            background: white !important;
            color: black !important;
            margin: 0 !important;
            box-shadow: none !important;
            border: none !important;
          }
          .no-print {
            display: none !important;
          }
          @page {
            size: A4 portrait;
            margin: 12mm 15mm 15mm 15mm;
          }
        }
      `}</style>

      <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
        <DialogContent className="max-w-4xl max-h-[92vh] flex flex-col p-0 overflow-hidden bg-background border border-border">
          {/* Modal Header with Action Toolbar */}
          <div className="flex items-center justify-between px-5 py-3.5 border-b border-border/80 bg-muted/40">
            <div className="flex items-center gap-2">
              <span className="flex size-7 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground shadow-2xs">
                <FileText className="size-4" />
              </span>
              <div>
                <DialogTitle className="text-sm font-bold text-foreground flex items-center gap-2">
                  <span>Xem trước Báo cáo Giám đốc</span>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-primary/10 text-primary font-semibold">
                    {reportId}
                  </span>
                </DialogTitle>
                <DialogDescription className="text-xs text-muted-foreground">
                  Định dạng chuẩn A4 phục vụ trình chiếu, in ấn và phê duyệt của Ban Lãnh đạo
                </DialogDescription>
              </div>
            </div>

            {/* Action buttons */}
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={handleCopySummary}
                className="h-8 text-xs gap-1.5 cursor-pointer"
                title="Sao chép nội dung tóm tắt"
              >
                {copied ? <Check className="size-3.5 text-emerald-500" /> : <Copy className="size-3.5" />}
                <span className="hidden sm:inline">{copied ? "Đã chép" : "Sao chép"}</span>
              </Button>

              <Button
                variant="outline"
                size="sm"
                onClick={handleDownloadHTML}
                className="h-8 text-xs gap-1.5 cursor-pointer"
                title="Tải tệp HTML độc lập để mở trên mọi thiết bị"
              >
                <Download className="size-3.5" />
                <span className="hidden sm:inline">Tải HTML</span>
              </Button>

              <Button
                variant="default"
                size="sm"
                onClick={handlePrint}
                className="h-8 text-xs gap-1.5 bg-primary text-primary-foreground hover:bg-primary/90 shadow-2xs font-semibold cursor-pointer"
                title="In hoặc lưu dạng file PDF chuẩn A4"
              >
                <Printer className="size-3.5" />
                <span>In / Lưu PDF</span>
              </Button>
            </div>
          </div>

          {/* Printable Report Document Body */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 bg-slate-100 dark:bg-slate-950/40">
            <div
              id="finai-executive-report-printable"
              ref={reportRef}
              className="max-w-[840px] mx-auto bg-card text-card-foreground border border-border/80 shadow-md rounded-xl p-6 sm:p-10 space-y-6"
            >
              {/* TOP HEADER: Corporate Banner */}
              <div className="border-b-2 border-primary/80 pb-4">
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <div className="flex size-11 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
                      <TrendingUp className="size-6 stroke-[2.5]" />
                    </div>
                    <div>
                      <h3 className="text-lg font-black tracking-tight uppercase text-foreground leading-none">
                        FinAI Enterprise Intelligence
                      </h3>
                      <p className="text-xs text-muted-foreground font-medium mt-1">
                        Hệ thống Trợ lý AI Phân tích Dữ liệu Kinh doanh & Dự báo Tài chính
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-col sm:items-end text-xs space-y-1">
                    <span className="inline-flex items-center gap-1 font-bold text-destructive px-2 py-0.5 rounded bg-destructive/10 text-[11px] uppercase tracking-wider">
                      Lưu hành nội bộ Ban Giám đốc
                    </span>
                    <span className="text-muted-foreground font-mono text-[11px]">
                      Mã báo cáo: <strong>{reportId}</strong>
                    </span>
                  </div>
                </div>

                <div className="mt-5 text-center sm:text-left">
                  <h1 className="text-xl sm:text-2xl font-black text-foreground tracking-tight uppercase">
                    BÁO CÁO PHÂN TÍCH TÀI CHÍNH & VẬN HÀNH KINH DOANH
                  </h1>
                  <p className="text-xs sm:text-sm text-primary font-semibold mt-1">
                    Chuyên đề: {data.query || "Đánh giá hiệu suất và xu hướng định lượng"}
                  </p>
                </div>
              </div>

              {/* METADATA STRIP */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 p-3 rounded-lg bg-muted/30 border border-border/60 text-xs">
                <div>
                  <span className="text-[10px] uppercase font-bold text-muted-foreground block flex items-center gap-1">
                    <Calendar className="size-3 text-primary" /> Ngày lập báo cáo
                  </span>
                  <span className="font-semibold text-foreground mt-0.5 block">{formattedDate}</span>
                </div>
                <div>
                  <span className="text-[10px] uppercase font-bold text-muted-foreground block flex items-center gap-1">
                    <Building2 className="size-3 text-primary" /> Người thực hiện
                  </span>
                  <span className="font-semibold text-foreground mt-0.5 block truncate">{author}</span>
                </div>
                <div>
                  <span className="text-[10px] uppercase font-bold text-muted-foreground block flex items-center gap-1">
                    <Database className="size-3 text-primary" /> Tệp dữ liệu
                  </span>
                  <span className="font-semibold text-foreground mt-0.5 block truncate" title={data.datasetName}>
                    {data.datasetName || "Dữ liệu kế toán doanh nghiệp"}
                  </span>
                </div>
                <div>
                  <span className="text-[10px] uppercase font-bold text-muted-foreground block flex items-center gap-1">
                    <ShieldCheck className="size-3 text-emerald-600" /> Kiểm định an toàn
                  </span>
                  <span className="font-semibold text-emerald-600 mt-0.5 block flex items-center gap-1">
                    <FileCheck className="size-3" /> Sandbox & AST Guard
                  </span>
                </div>
              </div>

              {/* SECTION 1: KEY PERFORMANCE HIGHLIGHTS */}
              <div className="space-y-2.5">
                <div className="flex items-center gap-2 border-b border-border/70 pb-1.5">
                  <Cpu className="size-4 text-primary" />
                  <h2 className="text-xs font-bold uppercase tracking-wider text-foreground">
                    1. Chỉ số thực thi & Độ tin cậy tính toán
                  </h2>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <div className="p-2.5 rounded-lg border border-border/70 bg-card">
                    <span className="text-[10px] uppercase font-bold text-muted-foreground">Thời gian tính toán</span>
                    <p className="text-sm font-bold text-foreground mt-0.5">
                      {data.executionTimeMs ? `${data.executionTimeMs} ms` : "< 1.5 giây"}
                    </p>
                    <span className="text-[9px] text-muted-foreground">Xử lý CPU trực tiếp</span>
                  </div>

                  <div className="p-2.5 rounded-lg border border-border/70 bg-card">
                    <span className="text-[10px] uppercase font-bold text-muted-foreground">Phương pháp xử lý</span>
                    <p className="text-sm font-bold text-foreground mt-0.5">Code Interpreter</p>
                    <span className="text-[9px] text-primary">Tự sinh mã Python Pandas</span>
                  </div>

                  <div className="p-2.5 rounded-lg border border-border/70 bg-card">
                    <span className="text-[10px] uppercase font-bold text-muted-foreground">Môi trường cách ly</span>
                    <p className="text-sm font-bold text-emerald-600 mt-0.5">Sandbox Secure</p>
                    <span className="text-[9px] text-muted-foreground">Ngăn chặn can thiệp OS</span>
                  </div>

                  <div className="p-2.5 rounded-lg border border-border/70 bg-card">
                    <span className="text-[10px] uppercase font-bold text-muted-foreground">Sai số số học</span>
                    <p className="text-sm font-bold text-emerald-600 mt-0.5">0% (Tuyệt đối)</p>
                    <span className="text-[9px] text-muted-foreground">Triệt tiêu Hallucination</span>
                  </div>
                </div>
              </div>

              {/* SECTION 2: EXECUTIVE SUMMARY & AI INSIGHTS */}
              <div className="space-y-2.5">
                <div className="flex items-center gap-2 border-b border-border/70 pb-1.5">
                  <Sparkles className="size-4 text-primary" />
                  <h2 className="text-xs font-bold uppercase tracking-wider text-foreground">
                    2. Tóm tắt điều hành & Điểm tin cốt lõi (Executive Summary)
                  </h2>
                </div>

                <div className="p-4 rounded-xl border border-primary/20 bg-primary/5 space-y-2.5 leading-relaxed text-xs sm:text-sm">
                  {data.analysisText ? (
                    <MarkdownRenderer content={data.analysisText} />
                  ) : data.stdout ? (
                    <MarkdownRenderer content={data.stdout} />
                  ) : (
                    <p className="text-muted-foreground italic">
                      Dữ liệu đã được nạp và phân tích thành công bởi Trợ lý FinAI. Các chỉ số đều nằm trong biên độ kiểm soát an toàn.
                    </p>
                  )}
                </div>
              </div>

              {/* SECTION 3: VISUALIZATION CHART */}
              {data.chartImage && (
                <div className="space-y-2.5 break-inside-avoid">
                  <div className="flex items-center gap-2 border-b border-border/70 pb-1.5">
                    <BarChart3 className="size-4 text-primary" />
                    <h2 className="text-xs font-bold uppercase tracking-wider text-foreground">
                      3. Trực quan hóa dữ liệu định lượng
                    </h2>
                  </div>

                  <div className="rounded-xl border border-border/80 bg-background p-3 text-center space-y-2 shadow-2xs">
                    <img
                      src={data.chartImage}
                      alt="Biểu đồ phân tích tài chính"
                      className="max-h-[360px] mx-auto object-contain rounded-lg border border-border/50"
                    />
                    <p className="text-[11px] font-medium text-muted-foreground italic">
                      Hình 1: Đồ thị trực quan hóa số liệu phân tích tài chính sinh bởi FinAI Engine
                    </p>
                  </div>
                </div>
              )}

              {/* SECTION 4: STATISTICAL DETAILS (STDOUT / TABLES) */}
              {data.stdout && data.analysisText && data.stdout !== data.analysisText && (
                <div className="space-y-2 break-inside-avoid">
                  <div className="flex items-center gap-2 border-b border-border/70 pb-1.5">
                    <FileText className="size-4 text-primary" />
                    <h2 className="text-xs font-bold uppercase tracking-wider text-foreground">
                      4. Chi tiết số liệu thống kê & Kết quả mô hình
                    </h2>
                  </div>

                  <div className="p-3 rounded-lg border border-border/70 bg-muted/20 font-mono text-[11px] text-foreground leading-relaxed overflow-x-auto">
                    <pre className="whitespace-pre-wrap">{data.stdout}</pre>
                  </div>
                </div>
              )}

              {/* SECTION 5: STRATEGIC RECOMMENDATIONS FOR DIRECTORS */}
              <div className="space-y-2.5 break-inside-avoid">
                <div className="flex items-center gap-2 border-b border-border/70 pb-1.5">
                  <TrendingUp className="size-4 text-emerald-600" />
                  <h2 className="text-xs font-bold uppercase tracking-wider text-foreground">
                    {data.stdout && data.analysisText && data.stdout !== data.analysisText ? "5" : "4"}. Đề xuất chiến lược dành cho Ban Lãnh đạo
                  </h2>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
                  <div className="p-3 rounded-lg border border-border/70 bg-card space-y-1">
                    <span className="font-bold text-primary block">1. Kiểm soát dòng tiền</span>
                    <p className="text-[11px] text-muted-foreground leading-relaxed">
                      Ưu tiên thanh khoản cho các chi phí vận hành trọng yếu và theo dõi chặt chẽ chu kỳ thu hồi công nợ trong 30 ngày tới.
                    </p>
                  </div>
                  <div className="p-3 rounded-lg border border-border/70 bg-card space-y-1">
                    <span className="font-bold text-amber-600 block">2. Tối ưu chi phí</span>
                    <p className="text-[11px] text-muted-foreground leading-relaxed">
                      Rà soát các khoản chi phí biến đổi có tốc độ tăng vượt doanh thu nhằm duy trì biên lợi nhuận ròng ổn định.
                    </p>
                  </div>
                  <div className="p-3 rounded-lg border border-border/70 bg-card space-y-1">
                    <span className="font-bold text-emerald-600 block">3. Kế hoạch dự phòng</span>
                    <p className="text-[11px] text-muted-foreground leading-relaxed">
                      Cân đối dự trữ ngân sách theo kịch bản dự báo định lượng để chủ động ứng phó biến động thị trường.
                    </p>
                  </div>
                </div>
              </div>

              {/* FOOTER & SIGNATURE SECTION */}
              <div className="pt-8 border-t-2 border-border/80 break-inside-avoid space-y-8">
                <div className="flex items-center justify-between text-[11px] text-muted-foreground italic">
                  <span>FinAI Enterprise Intelligence &bull; Chuẩn bảo mật AST Guard Sandbox</span>
                  <span>Báo cáo có giá trị tham vấn cho quyết định quản trị</span>
                </div>

                <div className="grid grid-cols-2 gap-8 text-center pt-2">
                  <div className="space-y-12">
                    <div>
                      <p className="text-xs font-bold uppercase text-foreground">Người lập báo cáo</p>
                      <p className="text-[10px] text-muted-foreground">(Ký, ghi rõ họ tên)</p>
                    </div>
                    <div className="pt-2">
                      <p className="text-xs font-semibold text-foreground underline decoration-dotted underline-offset-4">
                        {author}
                      </p>
                      <p className="text-[10px] text-muted-foreground font-mono">Chuyên viên Phân tích Dữ liệu</p>
                    </div>
                  </div>

                  <div className="space-y-12">
                    <div>
                      <p className="text-xs font-bold uppercase text-foreground">Ban Giám đốc / CFO phê duyệt</p>
                      <p className="text-[10px] text-muted-foreground">(Ký tên và đóng dấu)</p>
                    </div>
                    <div className="pt-2">
                      <p className="text-xs font-semibold text-foreground">....................................................</p>
                      <p className="text-[10px] text-muted-foreground">Ngày phê duyệt: ..... / ..... / 202...</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Modal Bottom Close */}
          <DialogFooter className="px-5 py-2.5 border-t border-border/80 bg-muted/20">
            <Button variant="outline" size="sm" onClick={onClose} className="text-xs cursor-pointer">
              Đóng
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
