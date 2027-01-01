"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle,
  Flag,
  QrCode,
  ShieldCheck,
  Star,
  WarningCircle,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import {
  createComplaint,
  fetchMessReviews,
  fetchReviewEligibility,
  isPreviewMode,
  issueQrToken,
  submitVerifiedReview,
  verifyQrVisit,
} from "@/lib/api";
import type {
  ComplaintCategory,
  MessReviewsSummary,
  ReviewEligibility,
} from "@/types/engagement";
import type { RankedMess } from "@/types/nearbite";

const COMPLAINT_CATEGORIES: { value: ComplaintCategory; label: string }[] = [
  { value: "hygiene", label: "Hygiene" },
  { value: "pricing", label: "Pricing / Coupon" },
  { value: "quantity", label: "Food Quantity" },
  { value: "quality", label: "Food Quality" },
  { value: "service", label: "Service / Timing" },
  { value: "other", label: "Other" },
];

interface MessEngagementSectionProps {
  mess: RankedMess;
  onMessMutated?: () => void;
}

export function MessEngagementSection({ mess, onMessMutated }: MessEngagementSectionProps) {
  const { user, token } = useAuth();
  const searchParams = useSearchParams();
  const preview = isPreviewMode();

  const [qrInput, setQrInput] = useState("");
  const [issuedQr, setIssuedQr] = useState<string | null>(null);
  const [qrStatus, setQrStatus] = useState<{ kind: "ok" | "err"; text: string } | null>(null);
  const [qrLoading, setQrLoading] = useState(false);

  const [reviewsData, setReviewsData] = useState<MessReviewsSummary | null>(null);
  const [eligibility, setEligibility] = useState<ReviewEligibility | null>(null);
  const [taste, setTaste] = useState(5);
  const [hygiene, setHygiene] = useState(5);
  const [quantity, setQuantity] = useState(4);
  const [affordability, setAffordability] = useState(5);
  const [comment, setComment] = useState("");
  const [reviewStatus, setReviewStatus] = useState<{ kind: "ok" | "err"; text: string } | null>(
    null,
  );
  const [reviewSubmitting, setReviewSubmitting] = useState(false);

  const [complaintOpen, setComplaintOpen] = useState(false);
  const [complaintCategory, setComplaintCategory] = useState<ComplaintCategory>("hygiene");
  const [complaintDesc, setComplaintDesc] = useState("");
  const [complaintStatus, setComplaintStatus] = useState<{
    kind: "ok" | "err";
    text: string;
  } | null>(null);
  const [complaintSubmitting, setComplaintSubmitting] = useState(false);

  useEffect(() => {
    const fromQuery = searchParams.get("qr");
    if (fromQuery) {
      setQrInput(fromQuery);
    }
  }, [searchParams]);

  const loadReviews = useCallback(() => {
    if (preview) return;
    fetchMessReviews(mess.id)
      .then((res) => setReviewsData(res))
      .catch((err: unknown) => {
        setReviewStatus({
          kind: "err",
          text: err instanceof Error ? err.message : "Could not load verified reviews.",
        });
      });

    if (token && user?.role === "customer") {
      fetchReviewEligibility(token, mess.id)
        .then((res) => setEligibility(res))
        .catch((err: unknown) => {
          setReviewStatus({
            kind: "err",
            text: err instanceof Error ? err.message : "Could not check review eligibility.",
          });
        });
    } else {
      setEligibility(null);
    }
  }, [mess.id, preview, token, user?.role]);

  useEffect(() => {
    loadReviews();
  }, [loadReviews]);

  async function handleIssueQr() {
    if (!token) return;
    setQrLoading(true);
    setQrStatus(null);
    try {
      const res = await issueQrToken(token, mess.id);
      setIssuedQr(res.token);
      setQrStatus({
        kind: "ok",
        text: `Token issued (valid ${Math.round(res.expires_in_seconds / 60)} min). Share with customers at the counter.`,
      });
    } catch (err: unknown) {
      setQrStatus({
        kind: "err",
        text: err instanceof Error ? err.message : "Could not issue QR token.",
      });
    } finally {
      setQrLoading(false);
    }
  }

  async function handleVerifyQr(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !qrInput.trim()) return;
    setQrLoading(true);
    setQrStatus(null);
    try {
      const res = await verifyQrVisit(token, { mess_id: mess.id, token: qrInput.trim() });
      setQrInput("");
      setQrStatus({
        kind: "ok",
        text: `Visit verified! Total verified visits: ${res.mess_visit_count}. You can now leave a Verified Review.`,
      });
      loadReviews();
      onMessMutated?.();
    } catch (err: unknown) {
      setQrStatus({
        kind: "err",
        text: err instanceof Error ? err.message : "QR verification failed.",
      });
    } finally {
      setQrLoading(false);
    }
  }

  async function handleReviewSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setReviewSubmitting(true);
    setReviewStatus(null);
    try {
      await submitVerifiedReview(token, mess.id, {
        taste,
        hygiene,
        quantity,
        affordability,
        comment: comment.trim(),
      });
      setComment("");
      setReviewStatus({ kind: "ok", text: "Verified Review published! Ratings updated." });
      loadReviews();
      onMessMutated?.();
    } catch (err: unknown) {
      setReviewStatus({
        kind: "err",
        text: err instanceof Error ? err.message : "Could not submit review.",
      });
    } finally {
      setReviewSubmitting(false);
    }
  }

  async function handleComplaintSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setComplaintSubmitting(true);
    setComplaintStatus(null);
    try {
      await createComplaint(token, {
        mess_id: mess.id,
        category: complaintCategory,
        description: complaintDesc.trim(),
      });
      setComplaintDesc("");
      setComplaintStatus({
        kind: "ok",
        text: "Complaint lodged and routed to the Regional Admin queue.",
      });
    } catch (err: unknown) {
      setComplaintStatus({
        kind: "err",
        text: err instanceof Error ? err.message : "Could not lodge complaint.",
      });
    } finally {
      setComplaintSubmitting(false);
    }
  }

  const isCustomer = Boolean(user && token && user.role === "customer");
  const isOwnerOrAdmin = Boolean(
    user && token && (user.role === "owner" || user.role === "admin"),
  );

  const ratingRows = [
    { label: "Taste", value: taste, setter: setTaste },
    { label: "Hygiene", value: hygiene, setter: setHygiene },
    { label: "Quantity", value: quantity, setter: setQuantity },
    { label: "Affordability", value: affordability, setter: setAffordability },
  ];

  return (
    <div className="mt-6 space-y-5">
      {/* QR Visit Verification */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-veg-soft text-veg">
              <QrCode size={20} weight="duotone" aria-hidden="true" />
            </span>
            <div>
              <h2 className="text-sm font-bold text-ink">QR Verified Visit</h2>
              <p className="text-xs text-ink-muted">
                Check in using the mess-bound QR token to verify your visit.
              </p>
            </div>
          </div>
          <span className="rounded-full bg-surface-warm px-2.5 py-1 text-[11px] font-bold text-ink tabular-nums">
            {mess.visitCount} visits
          </span>
        </div>

        {preview ? (
          <p className="mt-3 text-xs text-ink-muted">
            Connect the live backend to verify QR check-ins.
          </p>
        ) : isOwnerOrAdmin ? (
          <div className="mt-3 space-y-2.5">
            <button
              type="button"
              disabled={qrLoading}
              onClick={handleIssueQr}
              className="rounded-full bg-terracotta px-4 py-2 text-xs font-bold text-white shadow-cta hover:bg-terracotta-dark disabled:opacity-60"
            >
              {qrLoading ? "Generating..." : "Issue Mess QR Token"}
            </button>
            {issuedQr && (
              <div className="rounded-xl border border-border bg-canvas p-3">
                <p className="text-[11px] font-semibold text-ink-muted">
                  Active token (copy or share):
                </p>
                <p className="mt-1 break-all font-mono text-xs text-ink">{issuedQr}</p>
              </div>
            )}
          </div>
        ) : isCustomer ? (
          <form onSubmit={handleVerifyQr} className="mt-3 flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              value={qrInput}
              onChange={(e) => setQrInput(e.target.value)}
              placeholder="Paste Mess QR check-in token"
              aria-label="Mess QR check-in token"
              className="flex-1 rounded-xl border border-border bg-canvas px-3 py-2 font-mono text-xs text-ink placeholder:font-sans placeholder:text-ink-subtle focus:border-terracotta focus:outline-none"
            />
            <button
              type="submit"
              disabled={qrLoading || !qrInput.trim()}
              className="rounded-xl bg-veg px-4 py-2 text-xs font-bold text-white hover:opacity-95 disabled:opacity-50"
            >
              {qrLoading ? "Verifying..." : "Verify Visit"}
            </button>
          </form>
        ) : (
          <p className="mt-3 text-xs text-ink-muted">
            <Link href="/auth" className="font-semibold text-terracotta underline">
              Sign in as a Customer
            </Link>{" "}
            to check in with a mess QR token.
          </p>
        )}

        {qrStatus && (
          <p
            className={`mt-2.5 flex items-center gap-1.5 text-xs font-medium ${
              qrStatus.kind === "ok" ? "text-veg" : "text-terracotta"
            }`}
          >
            {qrStatus.kind === "ok" ? (
              <CheckCircle size={15} weight="fill" aria-hidden="true" />
            ) : (
              <WarningCircle size={15} weight="fill" aria-hidden="true" />
            )}
            <span>{qrStatus.text}</span>
          </p>
        )}
      </section>

      {/* Verified Reviews */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldCheck size={19} weight="fill" className="text-veg" aria-hidden="true" />
            <h2 className="text-sm font-bold text-ink">Verified Reviews</h2>
          </div>
          <span className="text-xs font-medium text-ink-muted tabular-nums">
            {reviewsData?.review_count ?? mess.ratings.reviewCount} verified
          </span>
        </div>

        {/* Review Submission Gate */}
        {!preview && isCustomer && eligibility && (
          <div className="mt-3 rounded-xl border border-border bg-canvas p-3.5">
            {eligibility.can_review ? (
              <form onSubmit={handleReviewSubmit} className="space-y-3">
                <p className="text-xs font-semibold text-veg">
                  Eligible via verified{" "}
                  {eligibility.verified_via === "order" ? "Order" : "QR Visit"}
                </p>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {ratingRows.map(({ label, value, setter }) => (
                    <div key={label} className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-ink">{label}</span>
                      <div className="flex gap-1">
                        {[1, 2, 3, 4, 5].map((n) => (
                          <button
                            key={n}
                            type="button"
                            onClick={() => setter(n)}
                            aria-label={`${label} ${n} out of 5`}
                            className={`flex h-7 w-7 items-center justify-center rounded-lg text-xs font-bold tabular-nums transition-colors ${
                              n <= value
                                ? "bg-amber text-white"
                                : "border border-border bg-surface text-ink-muted hover:text-ink"
                            }`}
                          >
                            {n}
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
                <textarea
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  rows={2}
                  maxLength={1000}
                  placeholder="Share taste, hygiene, quantity, or value notes..."
                  aria-label="Review comment"
                  className="w-full rounded-xl border border-border bg-surface px-3 py-2 text-xs text-ink placeholder:text-ink-subtle focus:border-terracotta focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={reviewSubmitting}
                  className="rounded-full bg-terracotta px-5 py-2 text-xs font-bold text-white shadow-cta hover:bg-terracotta-dark disabled:opacity-60"
                >
                  {reviewSubmitting ? "Submitting..." : "Submit Verified Review"}
                </button>
              </form>
            ) : (
              <p className="text-xs text-ink-muted">{eligibility.reason}</p>
            )}
          </div>
        )}

        {reviewStatus && (
          <p
            className={`mt-2.5 flex items-center gap-1.5 text-xs font-medium ${
              reviewStatus.kind === "ok" ? "text-veg" : "text-terracotta"
            }`}
          >
            {reviewStatus.kind === "ok" ? (
              <CheckCircle size={15} weight="fill" aria-hidden="true" />
            ) : (
              <WarningCircle size={15} weight="fill" aria-hidden="true" />
            )}
            <span>{reviewStatus.text}</span>
          </p>
        )}

        {/* Reviews List */}
        {reviewsData && reviewsData.reviews.length > 0 ? (
          <ul className="mt-4 divide-y divide-border">
            {reviewsData.reviews.map((rev) => (
              <li key={rev.id} className="py-3 first:pt-1 last:pb-0">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-bold text-ink">{rev.customer_name}</p>
                    <p className="text-[11px] font-medium text-veg">
                      Verified via {rev.verified_via === "order" ? "Order" : "QR Visit"}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-surface-warm px-2 py-0.5 text-xs font-bold text-ink tabular-nums">
                    <Star size={12} weight="fill" className="text-amber" aria-hidden="true" />
                    {rev.overall.toFixed(1)}
                  </span>
                </div>
                {rev.comment && (
                  <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">{rev.comment}</p>
                )}
                <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-ink-subtle tabular-nums">
                  <span>Taste {rev.taste}/5</span>
                  <span>Hygiene {rev.hygiene}/5</span>
                  <span>Qty {rev.quantity}/5</span>
                  <span>Value {rev.affordability}/5</span>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-xs text-ink-muted">
            {preview
              ? "Verified reviews load from the live backend database."
              : "No verified reviews yet. Complete an Order or verify a QR visit to be the first."}
          </p>
        )}
      </section>

      {/* Lodge a Complaint */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Flag size={18} className="text-ink-muted" aria-hidden="true" />
            <div>
              <h2 className="text-sm font-bold text-ink">Report an Issue</h2>
              <p className="text-xs text-ink-muted">
                Hygiene, pricing, or quantity concerns go to the Regional Admin.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setComplaintOpen((prev) => !prev)}
            className="shrink-0 rounded-full border border-border px-3.5 py-1.5 text-xs font-semibold text-ink hover:bg-surface-warm"
          >
            {complaintOpen ? "Close" : "Lodge Complaint"}
          </button>
        </div>

        {complaintOpen && (
          <div className="mt-3 border-t border-border pt-3">
            {preview || !isCustomer ? (
              <p className="text-xs text-ink-muted">
                {preview ? (
                  "Connect the live backend to submit Complaints."
                ) : (
                  <>
                    <Link href="/auth" className="font-semibold text-terracotta underline">
                      Sign in as a Customer
                    </Link>{" "}
                    to submit a formal Complaint.
                  </>
                )}
              </p>
            ) : (
              <form onSubmit={handleComplaintSubmit} className="space-y-3">
                <div>
                  <label
                    htmlFor="complaint-category"
                    className="block text-xs font-semibold text-ink"
                  >
                    Category
                  </label>
                  <select
                    id="complaint-category"
                    value={complaintCategory}
                    onChange={(e) => setComplaintCategory(e.target.value as ComplaintCategory)}
                    className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2 text-xs text-ink focus:border-terracotta focus:outline-none"
                  >
                    {COMPLAINT_CATEGORIES.map((cat) => (
                      <option key={cat.value} value={cat.value}>
                        {cat.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label
                    htmlFor="complaint-description"
                    className="block text-xs font-semibold text-ink"
                  >
                    Details
                  </label>
                  <textarea
                    id="complaint-description"
                    required
                    minLength={10}
                    rows={3}
                    value={complaintDesc}
                    onChange={(e) => setComplaintDesc(e.target.value)}
                    placeholder="Describe the issue clearly (at least 10 characters)..."
                    className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2 text-xs text-ink placeholder:text-ink-subtle focus:border-terracotta focus:outline-none"
                  />
                </div>
                <div className="flex items-center gap-3">
                  <button
                    type="submit"
                    disabled={complaintSubmitting}
                    className="rounded-full bg-terracotta px-5 py-2 text-xs font-bold text-white shadow-cta hover:bg-terracotta-dark disabled:opacity-60"
                  >
                    {complaintSubmitting ? "Submitting..." : "Submit Complaint"}
                  </button>
                  <Link
                    href="/orders?tab=complaints"
                    className="text-xs font-semibold text-terracotta hover:underline"
                  >
                    Track my complaints
                  </Link>
                </div>
              </form>
            )}

            {complaintStatus && (
              <p
                className={`mt-2.5 flex items-center gap-1.5 text-xs font-medium ${
                  complaintStatus.kind === "ok" ? "text-veg" : "text-terracotta"
                }`}
              >
                {complaintStatus.kind === "ok" ? (
                  <CheckCircle size={15} weight="fill" aria-hidden="true" />
                ) : (
                  <WarningCircle size={15} weight="fill" aria-hidden="true" />
                )}
                <span>{complaintStatus.text}</span>
              </p>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
