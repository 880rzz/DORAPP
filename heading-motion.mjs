/* A progressive, one-time entrance on the atlas homepage. Keep semantic text in place. */
const root = document.querySelector("body.world-home main");
const preference = matchMedia("(prefers-reduced-motion: reduce)");

if (root && !preference.matches && "IntersectionObserver" in window &&
    typeof HTMLElement.prototype.animate === "function") {
  const running = new Set();
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const title = entry.target;
      observer.unobserve(title);
      if (preference.matches) continue;
      title.dataset.headingMotion = "entering";
      const effect = title.animate([
        { opacity: .76, transform: "translateY(7px)" },
        { opacity: 1, transform: "translateY(0)" }
      ], { duration: 380, easing: "cubic-bezier(.22,.68,.28,1)" });
      running.add(effect);
      effect.finished.catch(() => {}).then(() => {
        running.delete(effect);
        title.dataset.headingMotion = "entered";
      });
    }
  }, { threshold: .16, rootMargin: "0px 0px -7% 0px" });

  for (const title of root.querySelectorAll("h1,h2")) {
    const rect = title.getBoundingClientRect();
    // Prevent the old scroll-timeline effect from competing on the homepage only.
    title.style.animationName = "none";
    // Leave the opening view and any restored scroll position readable on load.
    if (rect.height && rect.top < innerHeight && rect.bottom > 0) continue;
    observer.observe(title);
  }

  preference.addEventListener("change", event => {
    if (!event.matches) return;
    observer.disconnect();
    for (const effect of running) effect.cancel();
  });
}
