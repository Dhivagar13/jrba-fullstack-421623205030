"use strict";

var loginForm = document.getElementById("login-form");
var registerForm = document.getElementById("register-form");
var loginEmail = document.getElementById("login-email");
var loginPassword = document.getElementById("login-password");
var regName = document.getElementById("reg-name");
var regEmail = document.getElementById("reg-email");
var regPassword = document.getElementById("reg-password");
var userInfo = document.getElementById("user-info");
var logoutBtn = document.getElementById("logout-btn");
var messageEl = document.getElementById("message");
var myBookingsEl = document.getElementById("my-bookings");
var courtSelect = document.getElementById("court-select");
var dateInput = document.getElementById("date-input");
var hoursSelect = document.getElementById("hours-select");
var slotsEl = document.getElementById("slots");
var quoteEl = document.getElementById("quote");
var bookBtn = document.getElementById("book-btn");

var selectedHour = null;

var NETWORK_MESSAGE =
  "Server cannot be reached. Please check that the server is running and try again.";

function setMessage(text) {
  messageEl.textContent = text ? String(text) : "";
}

function setQuoteText(text) {
  quoteEl.textContent = text ? String(text) : "";
}

function showLoggedIn(user, fallbackName) {
  var name = "";
  if (user && typeof user === "object") {
    name = user.name || user.full_name || user.username || user.email || "";
  }
  if (!name) {
    name = fallbackName || "user";
  }
  userInfo.textContent = "Logged in as " + name;
  logoutBtn.hidden = false;
  loginForm.hidden = true;
  registerForm.hidden = true;
  return name;
}

function showLoggedOut() {
  userInfo.textContent = "";
  logoutBtn.hidden = true;
  loginForm.hidden = false;
  registerForm.hidden = false;
}

function extractUser(data) {
  if (data && typeof data === "object" && data.user && typeof data.user === "object") {
    return data.user;
  }
  if (data && typeof data === "object") {
    return data;
  }
  return {};
}

function extractList(data, keys) {
  if (Array.isArray(data)) {
    return data;
  }
  if (data && typeof data === "object") {
    for (var i = 0; i < keys.length; i++) {
      if (Array.isArray(data[keys[i]])) {
        return data[keys[i]];
      }
    }
    if (Array.isArray(data.data)) {
      return data.data;
    }
    if (data.data && typeof data.data === "object") {
      for (var j = 0; j < keys.length; j++) {
        if (Array.isArray(data.data[keys[j]])) {
          return data.data[keys[j]];
        }
      }
    }
  }
  return [];
}

// AI-assisted (OpenCode), checked by me in the browser with 401/400/409 responses
function errorMessageFrom(data, fallback) {
  var fallbackText = fallback || "Something went wrong. Please try again.";
  if (!data || typeof data !== "object") {
    return fallbackText;
  }

  var parts = [];

  function pushPart(value) {
    if (value === null || value === undefined) {
      return;
    }
    if (Array.isArray(value)) {
      value.forEach(pushPart);
      return;
    }
    if (typeof value === "object") {
      Object.keys(value).forEach(function (key) {
        pushPart(value[key]);
      });
      return;
    }
    var text = String(value).trim();
    if (text && parts.indexOf(text) === -1) {
      parts.push(text);
    }
  }

  if (typeof data.error === "string" && data.error.trim()) {
    pushPart(data.error);
  } else if (typeof data.error === "object" && data.error !== null) {
    pushPart(data.error);
  }

  if (typeof data.message === "string" && data.message.trim()) {
    pushPart(data.message);
  }
  if (typeof data.detail === "string" && data.detail.trim()) {
    pushPart(data.detail);
  }
  if (typeof data.title === "string" && data.title.trim()) {
    pushPart(data.title);
  }

  if (data.details && typeof data.details === "object") {
    pushPart(data.details);
  } else if (typeof data.details === "string") {
    pushPart(data.details);
  }
  if (data.errors && typeof data.errors === "object") {
    pushPart(data.errors);
  } else if (typeof data.errors === "string") {
    pushPart(data.errors);
  }
  if (data.validation_errors && typeof data.validation_errors === "object") {
    pushPart(data.validation_errors);
  }

  if (parts.length === 0) {
    return fallbackText;
  }
  return parts.join("; ");
}

async function readJsonSafe(response) {
  try {
    return await response.json();
  } catch (err) {
    return null;
  }
}

function parseBookedHours(data) {
  var explicitBooked = new Set();
  var explicitAvailable = new Set();
  var fromBookedKeys = [];
  var fromSlotUnknown = [];
  var fromTopUnknown = [];

  function consume(entries, source) {
    if (!Array.isArray(entries)) {
      return;
    }
    entries.forEach(function (entry) {
      var hourValue = null;
      var state = null;

      if (typeof entry === "number") {
        hourValue = entry;
      } else if (typeof entry === "string" && /^\s*\d+\s*$/.test(entry)) {
        hourValue = parseInt(entry, 10);
      } else if (entry && typeof entry === "object") {
        hourValue =
          entry.hour !== undefined
            ? entry.hour
            : entry.start_hour !== undefined
              ? entry.start_hour
              : entry.startHour !== undefined
                ? entry.startHour
                : entry.start;
        if (
          entry.booked === true ||
          entry.is_booked === true ||
          entry.isBooked === true ||
          entry.status === "booked" ||
          entry.status === "occupied"
        ) {
          state = "booked";
        } else if (entry.available === false || entry.is_available === false) {
          state = "booked";
        } else if (
          entry.available === true ||
          entry.is_available === true ||
          entry.status === "available"
        ) {
          state = "available";
        }
      }

      if (hourValue === null || hourValue === undefined || hourValue === "") {
        return;
      }
      var hour = Number(hourValue);
      if (!Number.isFinite(hour)) {
        return;
      }

      if (state === "booked") {
        explicitBooked.add(hour);
      } else if (state === "available") {
        explicitAvailable.add(hour);
      } else if (source === "booked") {
        fromBookedKeys.push(hour);
      } else if (source === "available") {
        explicitAvailable.add(hour);
      } else if (source === "slots") {
        fromSlotUnknown.push(hour);
      } else {
        fromTopUnknown.push(hour);
      }
    });
  }

  if (Array.isArray(data)) {
    consume(data, "top");
  } else if (data && typeof data === "object") {
    consume(data.slots, "slots");
    consume(data.available, "available");
    consume(data.booked_hours, "booked");
    consume(data.bookedHours, "booked");
    consume(data.booked, "booked");
    if (Array.isArray(data.bookings) && !Array.isArray(data.slots)) {
      consume(data.bookings, "booked");
    }
    if (
      !Array.isArray(data.slots) &&
      !Array.isArray(data.available) &&
      !Array.isArray(data.booked_hours) &&
      !Array.isArray(data.booked) &&
      Array.isArray(data.hours)
    ) {
      consume(data.hours, "top");
    }
  }

  fromBookedKeys.forEach(function (hour) {
    explicitBooked.add(hour);
  });
  fromSlotUnknown.forEach(function (hour) {
    explicitAvailable.add(hour);
  });
  if (fromTopUnknown.length > 8) {
    fromTopUnknown.forEach(function (hour) {
      explicitAvailable.add(hour);
    });
  } else {
    fromTopUnknown.forEach(function (hour) {
      explicitBooked.add(hour);
    });
  }

  var booked = new Set(explicitBooked);
  if (explicitAvailable.size > 0 && explicitBooked.size === 0) {
    for (var hour = 6; hour <= 21; hour++) {
      if (!explicitAvailable.has(hour)) {
        booked.add(hour);
      }
    }
  }
  return booked;
}

function normalizeQuote(quoteData) {
  if (!quoteData || typeof quoteData !== "object") {
    return { lines: [{}], subtotal: 0, gst: 0, total: 0, total_amount: 0 };
  }
  var lines = Array.isArray(quoteData.lines) ? quoteData.lines : [];
  if (lines.length === 0) {
    var count = Number(quoteData.hours) || 1;
    if (!Number.isFinite(count) || count < 1) {
      count = 1;
    }
    lines = [];
    for (var i = 0; i < count; i++) {
      lines.push({});
    }
  }
  var subtotal =
    quoteData.subtotal !== undefined && quoteData.subtotal !== null
      ? quoteData.subtotal
      : 0;
  var gst = quoteData.gst !== undefined && quoteData.gst !== null ? quoteData.gst : 0;
  var total;
  if (quoteData.total_amount !== undefined && quoteData.total_amount !== null) {
    total = quoteData.total_amount;
  } else if (quoteData.total !== undefined && quoteData.total !== null) {
    total = quoteData.total;
  } else if (quoteData.amount !== undefined && quoteData.amount !== null) {
    total = quoteData.amount;
  } else {
    total = Number(subtotal) + Number(gst);
  }
  return { lines: lines, subtotal: subtotal, gst: gst, total: total, total_amount: total };
}

function clearSelection() {
  selectedHour = null;
  var buttons = slotsEl.querySelectorAll("button");
  buttons.forEach(function (button) {
    button.classList.remove("selected");
  });
}

function clearSelectionAndQuote() {
  clearSelection();
  setQuoteText("");
}

async function fetchQuote() {
  if (selectedHour === null) {
    return;
  }
  var courtId = courtSelect.value;
  var playDate = dateInput.value;
  var hours = hoursSelect.value;
  if (!courtId || !playDate) {
    setQuoteText("Please choose a court and date.");
    return;
  }

  try {
    var url = buildQuoteUrl(courtId, playDate, selectedHour, hours);
    var response = await fetch(url);
    var data = await readJsonSafe(response);
    if (!response.ok) {
      setQuoteText(errorMessageFrom(data, "Could not get a quote."));
      return;
    }
    var quoteData =
      data && typeof data === "object" && data.quote && typeof data.quote === "object"
        ? data.quote
        : data;
    try {
      setQuoteText(quoteSummary(normalizeQuote(quoteData)));
    } catch (err) {
      setQuoteText("Could not get a quote.");
    }
  } catch (err) {
    setQuoteText(NETWORK_MESSAGE);
    setMessage(NETWORK_MESSAGE);
  }
}

function renderSlots(bookedHours) {
  slotsEl.replaceChildren();
  for (var hour = 6; hour <= 21; hour++) {
    var button = document.createElement("button");
    button.type = "button";
    button.dataset.hour = String(hour);
    button.textContent = slotLabel(hour);
    if (bookedHours.has(hour)) {
      button.className = "slot booked";
      button.disabled = true;
      button.setAttribute("aria-label", slotLabel(hour) + " booked");
    } else {
      button.className = "slot available";
      button.setAttribute("aria-label", slotLabel(hour) + " available");
      (function (btn, slotHour) {
        btn.addEventListener("click", function () {
          selectedHour = slotHour;
          var all = slotsEl.querySelectorAll("button");
          all.forEach(function (item) {
            item.classList.remove("selected");
          });
          btn.classList.add("selected");
          fetchQuote();
        });
      })(button, hour);
    }
    slotsEl.appendChild(button);
  }
}

async function loadSlots() {
  var courtId = courtSelect.value;
  var playDate = dateInput.value;
  selectedHour = null;

  if (!courtId || !playDate) {
    slotsEl.replaceChildren();
    var prompt = document.createElement("p");
    prompt.className = "slots-loading";
    prompt.textContent = "Loading...";
    slotsEl.appendChild(prompt);
    return;
  }

  slotsEl.replaceChildren();
  var loading = document.createElement("p");
  loading.className = "slots-loading";
  loading.textContent = "Loading...";
  slotsEl.appendChild(loading);

  try {
    var url =
      "/api/courts/" +
      encodeURIComponent(courtId) +
      "/slots?date=" +
      encodeURIComponent(playDate);
    var response = await fetch(url);
    var data = await readJsonSafe(response);
    if (!response.ok) {
      var msg = errorMessageFrom(data, "Could not load slots.");
      slotsEl.replaceChildren();
      var errorText = document.createElement("p");
      errorText.className = "slots-loading";
      errorText.textContent = msg;
      slotsEl.appendChild(errorText);
      setMessage(msg);
      return;
    }
    renderSlots(parseBookedHours(data));
  } catch (err) {
    slotsEl.replaceChildren();
    var failed = document.createElement("p");
    failed.className = "slots-loading";
    failed.textContent = NETWORK_MESSAGE;
    slotsEl.appendChild(failed);
    setMessage(NETWORK_MESSAGE);
  }
}

async function loadCourts() {
  try {
    var response = await fetch("/api/courts");
    var data = await readJsonSafe(response);
    if (!response.ok) {
      setMessage(errorMessageFrom(data, "Could not load courts."));
      return;
    }
    var courts = extractList(data, ["courts"]);
    courtSelect.replaceChildren();
    courts.forEach(function (court) {
      if (!court || typeof court !== "object") {
        return;
      }
      var id =
        court.id !== undefined
          ? court.id
          : court.court_id !== undefined
            ? court.court_id
            : "";
      if (id === "") {
        return;
      }
      var option = document.createElement("option");
      option.value = String(id);
      option.textContent =
        court.name ||
        court.court_name ||
        court.courtName ||
        "Court " + String(id);
      courtSelect.appendChild(option);
    });
  } catch (err) {
    setMessage(NETWORK_MESSAGE);
  }
}

function bookingField(booking, keys) {
  for (var i = 0; i < keys.length; i++) {
    if (booking[keys[i]] !== undefined && booking[keys[i]] !== null) {
      return booking[keys[i]];
    }
  }
  return "";
}

async function cancelBooking(bookingId) {
  try {
    var response = await fetch(
      "/api/bookings/" + encodeURIComponent(String(bookingId)) + "/cancel",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      }
    );
    var data = await readJsonSafe(response);
    if (!response.ok) {
      setMessage(errorMessageFrom(data, "Could not cancel booking."));
      return;
    }
    await loadSlots();
    await loadMyBookings();
    setMessage("Booking cancelled.");
  } catch (err) {
    setMessage(NETWORK_MESSAGE);
  }
}

async function loadMyBookings() {
  try {
    var response = await fetch("/api/bookings/mine");
    var data = await readJsonSafe(response);
    if (!response.ok) {
      myBookingsEl.replaceChildren();
      if (response.status === 401) {
        return;
      }
      setMessage(errorMessageFrom(data, "Could not load your bookings."));
      return;
    }

    var bookings = extractList(data, ["bookings"]);
    myBookingsEl.replaceChildren();

    bookings.forEach(function (booking) {
      if (!booking || typeof booking !== "object") {
        return;
      }
      var id = bookingField(booking, ["id", "booking_id"]);
      var courtName = bookingField(booking, [
        "court_name",
        "courtName",
        "court",
      ]);
      if (courtName && typeof courtName === "object") {
        courtName = courtName.name || "";
      }
      if (!courtName) {
        var courtIdValue = bookingField(booking, ["court_id", "courtId"]);
        courtName = courtIdValue !== "" ? "Court " + String(courtIdValue) : "Court booking";
      }
      var playDate = bookingField(booking, ["play_date", "date", "playDate"]);
      var startHour = bookingField(booking, [
        "start_hour",
        "startHour",
        "hour",
        "start",
      ]);
      var hoursValue = bookingField(booking, ["hours", "duration"]);
      var amount = bookingField(booking, [
        "amount",
        "total_amount",
        "total",
      ]);
      var status = bookingField(booking, ["status"]) || "";

      var hoursNumber = Number(hoursValue);
      var hoursText =
        hoursValue === ""
          ? ""
          : String(hoursValue) + (hoursNumber === 1 ? " hour" : " hours");

      var parts = [String(courtName)];
      if (playDate !== "") {
        parts.push(String(playDate));
      }
      if (startHour !== "") {
        parts.push(slotLabel(Number(startHour)));
      }
      if (hoursText) {
        parts.push(hoursText);
      }
      if (amount !== "") {
        parts.push(formatRupees(amount));
      }
      if (status !== "") {
        parts.push(String(status));
      }

      var li = document.createElement("li");
      if (id !== "") {
        li.dataset.id = String(id);
        li.setAttribute("data-id", String(id));
      }
      li.appendChild(document.createTextNode(parts.join(", ")));

      if (String(status) === "booked") {
        var cancelBtn = document.createElement("button");
        cancelBtn.type = "button";
        cancelBtn.className = "cancel-btn";
        cancelBtn.textContent = "Cancel";
        (function (btnId) {
          cancelBtn.addEventListener("click", function () {
            cancelBooking(btnId);
          });
        })(id);
        li.appendChild(document.createTextNode(" "));
        li.appendChild(cancelBtn);
      }

      myBookingsEl.appendChild(li);
    });
  } catch (err) {
    setMessage(NETWORK_MESSAGE);
  }
}

async function loadMe() {
  try {
    var response = await fetch("/api/auth/me");
    var data = await readJsonSafe(response);
    if (!response.ok) {
      showLoggedOut();
      if (response.status === 401) {
        return;
      }
      setMessage(errorMessageFrom(data, "Could not load your session."));
      return;
    }
    var user = extractUser(data);
    if (user && (user.name || user.email || user.id !== undefined)) {
      showLoggedIn(user, user.email || "");
      await loadMyBookings();
    } else {
      showLoggedOut();
    }
  } catch (err) {
    showLoggedOut();
    setMessage(NETWORK_MESSAGE);
  }
}

loginForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  var email = loginEmail.value;
  var password = loginPassword.value;
  try {
    var response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: email, password: password }),
    });
    var data = await readJsonSafe(response);
    if (!response.ok) {
      setMessage(errorMessageFrom(data, "Login failed. Please try again."));
      return;
    }
    var user = extractUser(data);
    var displayName = showLoggedIn(user, email.trim());
    await loadMyBookings();
    setMessage("Welcome back, " + displayName + "!");
  } catch (err) {
    setMessage(NETWORK_MESSAGE);
  }
});

registerForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  var name = regName.value;
  var email = regEmail.value;
  var password = regPassword.value;
  try {
    var response = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name, email: email, password: password }),
    });
    var data = await readJsonSafe(response);
    if (!response.ok) {
      setMessage(errorMessageFrom(data, "Registration failed. Please try again."));
      return;
    }
    var user = extractUser(data);
    var displayName = showLoggedIn(user, name.trim() || email.trim());
    await loadMyBookings();
    setMessage("Welcome, " + displayName + "! Your account is ready.");
  } catch (err) {
    setMessage(NETWORK_MESSAGE);
  }
});

logoutBtn.addEventListener("click", async function () {
  var logoutError = "";
  try {
    var response = await fetch("/api/auth/logout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });
    var data = await readJsonSafe(response);
    if (!response.ok) {
      logoutError = errorMessageFrom(data, "Could not log out.");
    }
  } catch (err) {
    logoutError = NETWORK_MESSAGE;
  }
  showLoggedOut();
  myBookingsEl.replaceChildren();
  clearSelectionAndQuote();
  setMessage(logoutError || "You have been logged out.");
});

courtSelect.addEventListener("change", async function () {
  clearSelectionAndQuote();
  await loadSlots();
});

dateInput.addEventListener("change", async function () {
  clearSelectionAndQuote();
  await loadSlots();
});

hoursSelect.addEventListener("change", function () {
  if (selectedHour !== null) {
    fetchQuote();
  }
});

bookBtn.addEventListener("click", async function () {
  if (selectedHour === null) {
    setMessage("Please select a slot");
    return;
  }

  var courtId = Number(courtSelect.value);
  var playDate = dateInput.value;
  var hours = Number(hoursSelect.value);
  var startHour = selectedHour;

  if (!courtSelect.value || !playDate) {
    setMessage("Please choose a court and date.");
    return;
  }

  try {
    var response = await fetch("/api/bookings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        court_id: courtId,
        date: playDate,
        start_hour: startHour,
        hours: hours,
      }),
    });
    var data = await readJsonSafe(response);

    if (!response.ok) {
      setMessage(errorMessageFrom(data, "Booking failed. Please try again."));
      if (response.status === 409) {
        clearSelectionAndQuote();
        await loadSlots();
        setMessage(errorMessageFrom(data, "Booking failed. Please try again."));
      }
      return;
    }

    var booking =
      data && typeof data === "object" && data.booking && typeof data.booking === "object"
        ? data.booking
        : data && typeof data === "object"
          ? data
          : {};
    var bookingId =
      booking.id !== undefined
        ? booking.id
        : booking.booking_id !== undefined
          ? booking.booking_id
          : data && data.booking_id !== undefined
            ? data.booking_id
            : data && data.id !== undefined
              ? data.id
              : "";
    var amount =
      booking.amount !== undefined && booking.amount !== null
        ? booking.amount
        : booking.total_amount !== undefined && booking.total_amount !== null
          ? booking.total_amount
          : booking.total !== undefined && booking.total !== null
            ? booking.total
            : data && data.amount !== undefined && data.amount !== null
              ? data.amount
              : data && data.total_amount !== undefined && data.total_amount !== null
                ? data.total_amount
                : null;

    var bookedText = "Booked!";
    if (bookingId !== "" && bookingId !== null && bookingId !== undefined) {
      bookedText += " Booking #" + String(bookingId);
    }
    if (amount !== null && amount !== undefined && amount !== "") {
      bookedText += " - " + formatRupees(amount);
    }

    clearSelectionAndQuote();
    await loadSlots();
    await loadMyBookings();
    setMessage(bookedText);
  } catch (err) {
    setMessage(NETWORK_MESSAGE);
  }
});

dateInput.value = todayISO();

(async function init() {
  await loadCourts();
  await loadSlots();
  await loadMe();
})();
