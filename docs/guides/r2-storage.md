# DineOS — Cloudflare R2 Object Storage Guide

**Product:** DineOS — *The Operating System for Restaurants*  
**Company:** Techmasters Innovations Pvt Ltd

---

## 1. Bucket & Key Architecture
DineOS separates public-facing restaurant assets from private financial/operational exports using two Cloudflare R2 buckets:
- **Public Bucket (`dineos-public`):** Served via Cloudflare CDN (`R2_PUBLIC_CDN_URL`) for approved restaurant logos, menu item photos, and banners.
- **Private Bucket (`dineos-private`):** Zero public access; accessed strictly via short-lived backend-generated **Pre-Signed URLs** (`5–15 min` expiry) for GST invoices, daily closing reports, and CSV/PDF exports.

### Mandatory Tenant-Scoped Object Key Structure
```text
restaurants/{restaurant_id}/logos/{uuid}.{ext}
restaurants/{restaurant_id}/menu/{uuid}.{ext}
restaurants/{restaurant_id}/banners/{uuid}.{ext}
restaurants/{restaurant_id}/invoices/{year}/{invoice_id}.pdf
restaurants/{restaurant_id}/reports/{year}/{report_id}.pdf
restaurants/{restaurant_id}/exports/{year}/{export_id}.csv
```

## 2. Upload Validation & Security Rules
- **File Type Validation:** Only allowlisted MIME types (`image/jpeg`, `image/png`, `image/webp` for media; `application/pdf`, `text/csv` for generated docs) verified by magic bytes/content-type.
- **Size Limits:** Menu/logo images max `5 MB`.
- **Key Ownership:** Backend always generates the object key using `TenantContext.restaurant_id`—never accepting raw R2 keys or paths from the client.
- **Database Storage:** PostgreSQL stores only the `object_key` and metadata (`mime_type`, `size_bytes`), never binary blobs.
