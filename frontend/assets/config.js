// Put your Render backend address here, without a slash at the end.
// This file is public, so never write passwords or the database URL in it.
window.API_URL = "https://plexus-techfest26.onrender.com/";

// On your own computer the backend serves this website itself, so nothing to change.
if (["localhost", "127.0.0.1"].includes(location.hostname)) {
  window.API_URL = location.port === "8000" ? "" : "http://localhost:8000";
}
