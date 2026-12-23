// QuLang documentation: colours the QuLang code on a page.
// It follows the same rules as the VS Code extension, and works on anything
// with the class qu. Text inside an <i> is a part to fill in, so it's left alone.

const KEYWORDS = new Set([
    "policy", "use", "catalogue", "param", "facts", "rule", "prefer", "forbid",
    "when", "needs", "from", "and", "or", "not", "is", "in",
    "one", "of", "set", "default", "years", "year", "bits",
]);

// The word after one of these is a name being made up.
const NAMES_COME_AFTER = new Set(["policy", "param", "rule"]);

// In order: a comment, text in quotes, a date or a number with its unit, an
// algorithm name, any other word.
const PIECES = /(#.*)|("[^"\n]*")|(\d{4}-\d{2}-\d{2}|\d+(?:[ \t]+(?:years?|bits)\b)?)|([A-Z][A-Za-z0-9-]*)|([a-z][a-z0-9_]*)/g;

function colour(text) {
    const out = document.createDocumentFragment();
    let done = 0;
    let previousWord = "";
    for (const match of text.matchAll(PIECES)) {
        const [piece, comment, quoted, number, algorithm, word] = match;
        const end = match.index + piece.length;
        let kind = "";
        if (comment) kind = "comment";
        else if (quoted || number) kind = "value";
        else if (algorithm) kind = "algorithm";
        else if (KEYWORDS.has(word)) kind = "keyword";
        else if (NAMES_COME_AFTER.has(previousWord) || text[end] === ":") kind = "name";
        previousWord = word || "";
        if (!kind) continue;

        const span = document.createElement("span");
        span.className = "qu-" + kind;
        span.textContent = piece;
        out.append(text.slice(done, match.index), span);
        done = end;
    }
    out.append(text.slice(done));
    return out;
}

function colourAll() {
    for (const block of document.querySelectorAll(".qu")) {
        for (const node of [...block.childNodes]) {
            if (node.nodeType === Node.TEXT_NODE) node.replaceWith(colour(node.textContent));
        }
    }
}

document.addEventListener("DOMContentLoaded", colourAll);
