document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("device-search-form");
  const input = document.getElementById("search");
  const cards = document.querySelectorAll(".device-card");

  if (!form || !input) return;

  const filterDevices = () => {
    const query = input.value.trim().toLowerCase();

    cards.forEach((card) => {
      const searchableText = card.dataset.search || "";
      card.hidden = query !== "" && !searchableText.includes(query);
    });
  };

  input.addEventListener("input", filterDevices);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    filterDevices();
  });
});
