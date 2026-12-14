const menuToggle = document.querySelector(".menu-toggle");
const primaryNavigation = document.querySelector("#primary-navigation");
const currentYear = document.querySelector("#current-year");
const localTime = document.querySelector("#local-time");
const themeToggle = document.querySelector(".theme-toggle");
const shareButton = document.querySelector("[data-share-post]");
const shareStatus = document.querySelector("[data-share-status]");

if (currentYear) {
  currentYear.textContent = String(new Date().getFullYear());
}

function updateLocalTime() {
  if (!localTime) {
    return;
  }

  const formattedTime = new Intl.DateTimeFormat("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
    hour12: false,
  }).format(new Date());

  localTime.textContent = `IST · Bengaluru ${formattedTime}`;
}

updateLocalTime();
window.setInterval(updateLocalTime, 60_000);

function updateThemeControl() {
  if (!themeToggle) {
    return;
  }

  const isDark = document.documentElement.dataset.theme === "dark";
  themeToggle.setAttribute("aria-label", isDark ? "Switch to light theme" : "Switch to dark theme");
  themeToggle.setAttribute("aria-pressed", String(isDark));
  themeToggle.title = isDark ? "Switch to light theme" : "Switch to dark theme";

  const themeColor = document.querySelector('meta[name="theme-color"]');
  themeColor?.setAttribute("content", isDark ? "#101713" : "#f6f7f4");
}

updateThemeControl();

if (shareButton && shareStatus) {
  shareButton.addEventListener("click", async () => {
    const shareData = {
      title: shareButton.dataset.shareTitle || document.title,
      url: window.location.href,
    };

    if (navigator.share) {
      try {
        await navigator.share(shareData);
        shareStatus.textContent = "Thanks for sharing.";
        return;
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") {
          shareStatus.textContent = "Sharing cancelled.";
          return;
        }
      }
    }

    try {
      await navigator.clipboard.writeText(shareData.url);
      shareStatus.textContent = "Link copied to clipboard.";
    } catch (error) {
      console.error("Unable to copy the article link.", error);
      shareStatus.textContent = `Copy this link: ${shareData.url}`;
    }
  });
}

if (menuToggle && primaryNavigation) {
  const closeMenu = () => {
    menuToggle.setAttribute("aria-expanded", "false");
    menuToggle.setAttribute("aria-label", "Open navigation");
    primaryNavigation.classList.remove("is-open");
  };

  menuToggle.addEventListener("click", () => {
    const isExpanded = menuToggle.getAttribute("aria-expanded") === "true";
    menuToggle.setAttribute("aria-expanded", String(!isExpanded));
    menuToggle.setAttribute("aria-label", isExpanded ? "Open navigation" : "Close navigation");
    primaryNavigation.classList.toggle("is-open", !isExpanded);
  });

  primaryNavigation.addEventListener("click", (event) => {
    if (event.target instanceof Element && event.target.closest("a")) {
      closeMenu();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menuToggle.getAttribute("aria-expanded") === "true") {
      closeMenu();
      menuToggle.focus();
    }
  });

  window.addEventListener("resize", () => {
    if (window.innerWidth > 640) {
      closeMenu();
    }
  });
}

const navigationLinks = document.querySelectorAll('.primary-nav a[href^="#"]');
const observedSections = document.querySelectorAll("main section[id]");

if ("IntersectionObserver" in window && navigationLinks.length) {
  const sectionObserver = new IntersectionObserver(
    (entries) => {
      const visibleSection = entries
        .filter((entry) => entry.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];

      if (!visibleSection) {
        return;
      }

      navigationLinks.forEach((link) => {
        const isCurrent = link.getAttribute("href") === `#${visibleSection.target.id}`;
        if (isCurrent) {
          link.setAttribute("aria-current", "true");
        } else {
          link.removeAttribute("aria-current");
        }
      });
    },
    { rootMargin: "-20% 0px -55%", threshold: [0.1, 0.35, 0.65] },
  );

  observedSections.forEach((section) => sectionObserver.observe(section));
}
