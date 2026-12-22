// Mobile sidebar toggle
const toggle = document.getElementById("menuToggle");
const backdrop = document.getElementById("backdrop");

if (toggle) {
  toggle.addEventListener("click", () => document.body.classList.toggle("sidebar-open"));
}
if (backdrop) {
  backdrop.addEventListener("click", () => document.body.classList.remove("sidebar-open"));
}

// Auto-dismiss flash messages after 6 seconds
document.querySelectorAll(".flash").forEach((el) => {
  setTimeout(() => el.remove(), 6000);
});