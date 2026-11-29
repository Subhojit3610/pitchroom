// "Draft with AI" box on the new/edit campaign page.
// Sends product, audience and goal to the server, then fills the campaign form with the draft.
// Nothing is saved here: the sponsor reviews the form and saves it as usual.
(function () {
    const box = document.getElementById("ai-draft");
    if (!box) return;
    const button = document.getElementById("ai-draft-button");
    const status = document.getElementById("ai-draft-status");
    const form = {
        title: document.getElementById("title"),
        description: document.getElementById("description"),
        goals: document.getElementById("goals"),
        niche: document.getElementById("niche"),
    };

    function showStatus(text, isError) {
        status.textContent = text;
        status.className = "small mt-2 " + (isError ? "text-danger" : "text-muted");
    }

    button.addEventListener("click", async function () {
        const notes = {
            product: document.getElementById("ai-product").value.trim(),
            audience: document.getElementById("ai-audience").value.trim(),
            goal: document.getElementById("ai-goal").value.trim(),
        };
        if (!notes.product || !notes.audience || !notes.goal) {
            showStatus("Fill in product, audience and goal first.", true);
            return;
        }
        if ((form.title.value.trim() || form.description.value.trim())
            && !confirm("Replace the current title, description and goals with an AI draft?")) {
            return;
        }

        button.disabled = true;
        showStatus("Drafting…", false);
        try {
            const response = await fetch(box.dataset.url, {
                method: "POST",
                headers: {"Content-Type": "application/json", "X-CSRFToken": box.dataset.csrf},
                body: JSON.stringify(notes),
            });
            // a non-JSON reply (e.g. the login page after the session ended) becomes {}
            const data = await response.json().catch(function () { return {}; });
            if (!response.ok || !data.title) {
                showStatus(data.error || "Something went wrong. Reload the page and try again.", true);
                return;
            }
            form.title.value = data.title;
            form.description.value = data.description;
            form.goals.value = data.goals;
            form.niche.value = data.niche;
            showStatus("Draft filled in. Review and edit before saving.", false);
        } catch (err) {
            showStatus("Couldn't reach the server. Try again.", true);
        } finally {
            button.disabled = false;
        }
    });
})();
