// Whole-number fields (number_input macro in _ui.html): show Indian digit grouping while typing,
// e.g. 300000 -> 3,00,000, and for money fields the amount in words ("3 lakh") below.
// Only digits are kept. The server removes the commas again (parse_int in utils.py).
(function () {
    const MAX_DIGITS = 10;  // the server's limit is 1,00,00,00,000 (10 digits)

    // "12345678" -> "1,23,45,678": last 3 digits, then groups of 2 (same rule as group_digits in utils.py)
    function group(digits) {
        if (digits.length <= 3) return digits;
        let head = digits.slice(0, -3);
        const groups = [];
        while (head.length > 2) {
            groups.unshift(head.slice(-2));
            head = head.slice(0, -2);
        }
        if (head) groups.unshift(head);
        return groups.join(",") + "," + digits.slice(-3);
    }

    // 300000 -> "3 lakh", 12500000 -> "1.25 crore", 45000 -> "45 thousand"
    function inWords(digits) {
        const n = Number(digits);
        const units = [[1e7, "crore"], [1e5, "lakh"], [1e3, "thousand"]];
        for (const [size, name] of units) {
            if (n >= size) return Number((n / size).toFixed(2)) + " " + name;
        }
        return "";
    }

    function format(input) {
        // remember how many digits are left of the cursor, so it can be put back after reformatting
        const cursor = input.selectionStart ?? input.value.length;
        const digitsBefore = input.value.slice(0, cursor).replace(/\D/g, "").length;

        let digits = input.value.replace(/\D/g, "").replace(/^0+(?=\d)/, "").slice(0, MAX_DIGITS);
        input.value = group(digits);

        const words = input.closest("[data-number-field]").querySelector("[data-number-words]");
        if (words) words.textContent = inWords(digits);

        if (document.activeElement === input) {
            let pos = 0, seen = 0;
            while (pos < input.value.length && seen < digitsBefore) {
                if (/\d/.test(input.value[pos])) seen++;
                pos++;
            }
            input.setSelectionRange(pos, pos);
        }
    }

    document.querySelectorAll("input[data-number]").forEach(function (input) {
        format(input);  // values from the server arrive as plain digits
        input.addEventListener("input", function () { format(input); });
    });
})();
