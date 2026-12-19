async function updateDashboard() {
  const statusText = document.getElementById("poll-status");
  const liveDot = document.getElementById("live-dot");

  try {
    const response = await fetch("/api/metrics");
    if (!response.ok) throw new Error("API error");
    const data = await response.json();

    // Update top summary numbers
    document.getElementById("total-count").textContent = data.total;
    document.getElementById("up-count").textContent = data.up;
    document.getElementById("down-count").textContent = data.down;

    // Update each device card in place
    data.devices.forEach(dev => {
      const card = document.getElementById(`card-${dev.name}`);
      const badge = document.getElementById(`status-${dev.name}`);

      document.getElementById(`ip-${dev.name}`).textContent = dev.ip;
      document.getElementById(`cpu-${dev.name}`).textContent = dev.cpu;
      document.getElementById(`mem-${dev.name}`).textContent = dev.memory;
      document.getElementById(`ifdown-${dev.name}`).textContent = dev.interfaces_down;
      document.getElementById(`uptime-${dev.name}`).textContent = dev.uptime;

      if (dev.status === "up") {
        badge.textContent = "Online";
        badge.className = "bg-green-100 text-green-800 text-xs px-2.5 py-0.5 rounded font-medium";
        card.classList.remove("border-red-400", "bg-red-50/30");
        card.classList.add("border-gray-200");
      } else {
        badge.textContent = "Offline";
        badge.className = "bg-red-100 text-red-800 text-xs px-2.5 py-0.5 rounded font-medium";
        card.classList.remove("border-gray-200");
        card.classList.add("border-red-400", "bg-red-50/30");
      }
    });

    liveDot.className = "h-2.5 w-2.5 rounded-full bg-green-500";
    statusText.textContent = `Live • Updated ${new Date().toLocaleTimeString()}`;

  } catch (err) {
    liveDot.className = "h-2.5 w-2.5 rounded-full bg-red-500";
    statusText.textContent = "Server disconnected — retrying...";
  } finally {
    // Poll every 3 seconds without page reload
    setTimeout(updateDashboard, 3000);
  }
}

document.addEventListener("DOMContentLoaded", updateDashboard);
