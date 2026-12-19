# FormAI Fill (demo extension)

Demo only. Not a product.

## Load
1. Sign in to FormAI at http://localhost:3000 and finish at least one application (upload a CV + form).
2. chrome://extensions -> Developer mode -> Load unpacked -> pick this `extension/` folder.
3. Open `demo-form.html`. For `file://` pages, enable "Allow access to file URLs" on the extension's details page,
   or serve the folder: `cd extension && python -m http.server 8080`, then open http://localhost:8080/demo-form.html.
4. Click the extension icon -> "Fill with FormAI". Green outline = auto_fill, amber = needs_review.
   Popup says "Filled N of M fields".
5. On a tab whose URL ends in `.pdf` the popup shows "Open in FormAI" (opens /upload). PDFs are not filled in the tab.

## Auth
The popup (an extension page) calls `http://localhost:3000/api/backend/extension/map` with `credentials: "include"`.
`host_permissions` for localhost:3000 lets the extension bypass CORS and send the app's NextAuth session cookie, so the
existing Next proxy mints the backend JWT as usual. No token, secret, CORS or frontend change. Not signed in -> 401.

## Backend
`POST /api/extension/map` (login_required): uses the user's most recent finished job's record, maps with the offline
LocalProvider (rules only, no LLM quota), audits `extension_fill`. 404 if no finished job.
Password, hidden, file, radio, button and payment-card-looking fields are never collected or touched.
