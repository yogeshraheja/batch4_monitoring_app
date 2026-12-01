/** Toggle SSH required fields when hostname is loopback (localhost / 127.x). */
(function () {
  const hostInput = document.getElementById("hostname");
  const userInput = document.getElementById("ssh_username");
  const passInput = document.getElementById("ssh_password");
  const portInput = document.getElementById("ssh_port");
  const hint = document.getElementById("loopback-hint");
  const form = document.getElementById("add-server-form");
  if (!hostInput || !form) {
    return;
  }

  const LOOPBACK_NAMES = new Set([
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
  ]);

  function normalizeHost(raw) {
    let h = (raw || "").trim();
    for (const p of ["http://", "https://", "ssh://"]) {
      if (h.toLowerCase().startsWith(p)) {
        h = h.slice(p.length);
      }
    }
    h = h.split("/")[0];
    if (h.includes(":") && !h.startsWith(":")) {
      const [left, right] = h.rsplit(":", 1);
      if (right && /^\d+$/.test(right)) {
        h = left;
      }
    }
    return h.toLowerCase();
  }

  function isLoopback(raw) {
    const h = normalizeHost(raw);
    if (LOOPBACK_NAMES.has(h)) {
      return true;
    }
    if (h === "::1" || h === "127.0.0.1" || h.startsWith("127.")) {
      return true;
    }
    return false;
  }

  function updateSshRequirements() {
    const loopback = isLoopback(hostInput.value);
    [userInput, passInput, portInput].forEach((el) => {
      if (!el) {
        return;
      }
      if (loopback) {
        el.removeAttribute("required");
      } else {
        el.setAttribute("required", "required");
      }
    });
    if (hint) {
      hint.hidden = !loopback;
    }
  }

  hostInput.addEventListener("input", updateSshRequirements);
  hostInput.addEventListener("blur", updateSshRequirements);
  updateSshRequirements();

  form.addEventListener("submit", () => {
    if (isLoopback(hostInput.value)) {
      if (userInput && !userInput.value) {
        userInput.value = "local";
      }
      if (passInput && !passInput.value) {
        passInput.value = "-";
      }
    }
  });
})();