// Electron sends the one-time local login link to the system browser.
// The dashboard polls the backend for completion in both environments.
export function loginWindow() {
  if (navigator.userAgent.includes("Electron/")) {
    return {
      closed: false,
      close() {},
      location: { replace: (url) => window.open(url, "_blank", "noopener") },
    };
  }
  const popup = window.open("about:blank", "_blank");
  if (popup) popup.opener = null;
  return popup;
}
