// "Check with AI" panel on the admin campaign page.
// Asks the server for a suggested risk level and shows it. Nothing is saved: the admin decides
// whether to flag the campaign with the usual button.
(function () {
    const box = document.getElementById("ai-check");
    if (!box) return;
    const button = document.getElementById("ai-check-button");
    const status = document.getElementById("ai-check-status");
    const result = document.getElementById("ai-check-result");
    const pill = document.getElementById("ai-check-risk");
    const reasons = document.getElementById("ai-check-reasons");
    // reuse the existing pill colours: green, amber, red
    const RISKS = {
        ok: {label: "OK", css: "accepted"},
        review: {label: "Needs review", css: "pending"},
        high: {label: "High risk", css: "rejected"},
    };

    button.addEventListener("click", async function () {
        button.disabled = true;
        result.hidden = true;
        status.className = "small mt-2 text-muted";
        status.textContent = "Checking…";
        try {
            const response = await fetch(box.dataset.url, {
                method: "POST",
                // JSON body so an expired CSRF token gets a JSON error, not a redirect (see utils.py)
                headers: {"Content-Type": "application/json", "X-CSRFToken": box.dataset.csrf},
                body: "{}",
            });
            // a non-JSON reply (e.g. the login page after the session ended) becomes {}
            const data = await response.json().catch(function () { return {}; });
            const risk = RISKS[data.risk];
            if (!response.ok || !risk) {
                status.className = "small mt-2 text-danger";
                status.textContent = data.error || "Something went wrong. Reload the page and try again.";
                return;
            }
            status.textContent = "";
            pill.className = "status " + risk.css;
            pill.textContent = risk.label;
            reasons.replaceChildren();  // textContent below, so Gemini's text is never treated as HTML
            data.reasons.forEach(function (reason) {
                const item = document.createElement("li");
                item.textContent = reason;
                reasons.appendChild(item);
            });
            result.hidden = false;
        } catch (err) {
            status.className = "small mt-2 text-danger";
            status.textContent = "Couldn't reach the server. Try again.";
        } finally {
            button.disabled = false;
        }
    });
})();
