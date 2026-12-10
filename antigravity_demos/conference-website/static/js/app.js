/**
 * ==========================================================================
 * CONFERENCE APP CORE LOGIC (VANILLA JS)
 * ==========================================================================
 */

// Application State
let conferenceData = {
    conference: {},
    events: [],
    categories: {}
};

let activeCategory = "all";
let searchQuery = "";

// Element Selectors
const searchInput = document.getElementById("searchInput");
const clearSearchBtn = document.getElementById("clearSearchBtn");
const categoryPills = document.querySelectorAll(".category-pill");
const scheduleTimeline = document.getElementById("scheduleTimeline");
const emptyState = document.getElementById("emptyState");
const resetFiltersBtn = document.getElementById("resetFiltersBtn");
const searchStatus = document.getElementById("searchStatus");
const themeToggleBtn = document.getElementById("themeToggleBtn");
const talkModal = document.getElementById("talkModal");

// Countdown elements
const daysNum = document.getElementById("days");
const hoursNum = document.getElementById("hours");
const minutesNum = document.getElementById("minutes");
const secondsNum = document.getElementById("seconds");

/**
 * Initialize Application
 */
document.addEventListener("DOMContentLoaded", () => {
    // 1. Initialize Theme Toggler
    initTheme();
    
    // 2. Fetch Conference Data for Client-side Search and Modals
    fetchConferenceData();
    
    // 3. Set Up Search Input Event Listeners
    if (searchInput) {
        // Sync query if server-side rendered query exists
        searchQuery = searchInput.value.trim().toLowerCase();
        toggleClearButton();
        
        searchInput.addEventListener("input", (e) => {
            searchQuery = e.target.value.trim().toLowerCase();
            toggleClearButton();
            filterSchedule();
        });
    }
    
    if (clearSearchBtn) {
        clearSearchBtn.addEventListener("click", () => {
            searchInput.value = "";
            searchQuery = "";
            toggleClearButton();
            searchInput.focus();
            filterSchedule();
        });
    }
    
    // 4. Set Up Category Filters
    categoryPills.forEach(pill => {
        pill.addEventListener("click", () => {
            categoryPills.forEach(p => {
                p.classList.remove("active");
                p.setAttribute("aria-selected", "false");
            });
            pill.classList.add("active");
            pill.setAttribute("aria-selected", "true");
            
            activeCategory = pill.getAttribute("data-category");
            filterSchedule();
        });
    });
    
    // 5. Reset Filters button handler
    if (resetFiltersBtn) {
        resetFiltersBtn.addEventListener("click", resetAllFilters);
    }
    
    // 6. Native dialog dismiss fallback for older browsers (e.g., older Safari)
    initDialogDismissFallback();
    
    // 7. Enable keyboard click support (A11y) on timeline cards
    initKeyboardCardControls();
});

/**
 * Fetch Conference Data from Server-side API
 */
async function fetchConferenceData() {
    try {
        const response = await fetch("/api/talks");
        if (!response.ok) throw new Error("Failed to fetch schedule data");
        const data = await response.json();
        
        conferenceData = data;
        
        // Start Live Countdown
        initCountdown(data.conference.countdown_iso);
        
        // Initial filter run (to sync with server-side rendered states if query params are present)
        const activePill = document.querySelector(".category-pill.active");
        if (activePill) {
            activeCategory = activePill.getAttribute("data-category");
        }
        filterSchedule();
        
    } catch (error) {
        console.error("Error loading conference data:", error);
        // Fail gracefully; server-rendered content is already displayed
    }
}

/**
 * Filter Timetable / Schedule in Real-time
 */
function filterSchedule() {
    const isSearching = searchQuery.length > 0 || activeCategory !== "all";
    let visibleTalksCount = 0;
    let totalTalksCount = 0;
    
    // Retrieve all timeline event nodes
    const eventNodes = scheduleTimeline.querySelectorAll(".timeline-event");
    
    eventNodes.forEach(node => {
        const eventId = node.id;
        const event = conferenceData.events.find(e => e.id === eventId);
        
        if (!event) return;
        
        // 1. If it's a break, handle visibility based on search context
        if (event.type === "break") {
            if (isSearching) {
                // Hide breaks during active searches to keep results highly focused
                node.classList.add("hidden");
            } else {
                // Show breaks when browsing the full timeline context
                node.classList.remove("hidden");
            }
            return;
        }
        
        // 2. Filter talks
        totalTalksCount++;
        const categoryMatch = (activeCategory === "all" || String(event.category_id) === activeCategory);
        let queryMatch = false;
        
        if (!searchQuery) {
            queryMatch = true;
        } else {
            // Match Title
            if (event.title.toLowerCase().includes(searchQuery)) {
                queryMatch = true;
            }
            // Match Description
            else if (event.description.toLowerCase().includes(searchQuery)) {
                queryMatch = true;
            }
            // Match Speakers
            else {
                for (const speaker of event.speakers) {
                    const fullName = `${speaker.first_name} ${speaker.last_name}`.toLowerCase();
                    if (fullName.includes(searchQuery) || 
                        speaker.role.toLowerCase().includes(searchQuery) || 
                        speaker.company.toLowerCase().includes(searchQuery)) {
                        queryMatch = true;
                        break;
                    }
                }
            }
        }
        
        // Toggle visibility
        if (categoryMatch && queryMatch) {
            node.classList.remove("hidden");
            visibleTalksCount++;
        } else {
            node.classList.add("hidden");
        }
    });
    
    // 3. Manage Empty State & Screen Reader Announcements
    if (totalTalksCount > 0) {
        if (visibleTalksCount === 0) {
            emptyState.style.display = "flex";
            scheduleTimeline.style.display = "none";
            updateSearchStatus("No sessions match your search terms.");
        } else {
            emptyState.style.display = "none";
            scheduleTimeline.style.display = "flex";
            
            if (isSearching) {
                updateSearchStatus(`Found ${visibleTalksCount} session${visibleTalksCount === 1 ? '' : 's'} matching your filters.`);
            } else {
                updateSearchStatus("");
            }
        }
    }
}

/**
 * Update accessible screen-reader notification
 */
function updateSearchStatus(message) {
    if (searchStatus) {
        searchStatus.textContent = message;
    }
}

/**
 * Toggle search clear (X) button visibility
 */
function toggleClearButton() {
    if (clearSearchBtn) {
        clearSearchBtn.style.display = searchQuery ? "flex" : "none";
    }
}

/**
 * Reset all active search filters
 */
function resetAllFilters() {
    if (searchInput) {
        searchInput.value = "";
        searchQuery = "";
        toggleClearButton();
    }
    
    activeCategory = "all";
    categoryPills.forEach(pill => {
        if (pill.getAttribute("data-category") === "all") {
            pill.classList.add("active");
            pill.setAttribute("aria-selected", "true");
        } else {
            p.classList.remove("active");
            p.setAttribute("aria-selected", "false");
        }
    });
    
    // Re-run filter
    filterSchedule();
    if (searchInput) searchInput.focus();
}

/**
 * Open Talk Details Dialog Modal
 */
window.openTalkDetails = function(eventId) {
    const event = conferenceData.events.find(e => e.id === eventId);
    if (!event || event.type !== "talk") return;
    
    const modalCategoryTag = document.getElementById("modalCategoryTag");
    const modalTimeText = document.getElementById("modalTimeText");
    const modalTalkTitle = document.getElementById("modalTalkTitle");
    const modalTalkDescription = document.getElementById("modalTalkDescription");
    const modalSpeakersContainer = document.getElementById("modalSpeakersContainer");
    const speakersLabel = document.getElementById("speakersLabel");
    
    // 1. Populate category tag
    modalCategoryTag.className = `talk-category-tag category-${event.category_id}`;
    modalCategoryTag.textContent = event.category_name;
    
    // 2. Populate time and titles (safely with textContent!)
    modalTimeText.textContent = `${event.start_time} - ${event.end_time}`;
    modalTalkTitle.textContent = event.title;
    modalTalkDescription.textContent = event.description;
    
    // 3. Clear and rebuild speakers section using SECURE DOM creation
    modalSpeakersContainer.replaceChildren();
    
    // Update speaker label count
    speakersLabel.textContent = event.speakers.length > 1 ? "SPEAKERS" : "SPEAKER";
    
    event.speakers.forEach(speaker => {
        // Build card container
        const card = document.createElement("div");
        card.className = "modal-speaker-card";
        
        // Left side containing details
        const leftWrap = document.createElement("div");
        leftWrap.className = "modal-speaker-left";
        
        // Initials avatar
        const avatar = document.createElement("div");
        avatar.className = "modal-speaker-avatar";
        avatar.textContent = `${speaker.first_name[0]}${speaker.last_name[0]}`;
        
        // Info texts
        const info = document.createElement("div");
        info.className = "speaker-avatar-info";
        
        const name = document.createElement("div");
        name.className = "modal-speaker-name";
        name.textContent = `${speaker.first_name} ${speaker.last_name}`;
        
        const role = document.createElement("div");
        role.className = "modal-speaker-title";
        role.textContent = speaker.role;
        
        const company = document.createElement("div");
        company.className = "modal-speaker-company";
        company.textContent = speaker.company;
        
        // Assemble left side
        info.appendChild(name);
        info.appendChild(role);
        info.appendChild(company);
        leftWrap.appendChild(avatar);
        leftWrap.appendChild(info);
        
        // Right side containing LinkedIn link
        const lnLink = document.createElement("a");
        lnLink.className = "speaker-linkedin-btn";
        lnLink.href = speaker.linkedin_url;
        lnLink.target = "_blank";
        lnLink.rel = "noopener noreferrer";
        lnLink.setAttribute("aria-label", `View ${speaker.first_name} ${speaker.last_name}'s LinkedIn profile`);
        
        // SVG Icon for LinkedIn
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("fill", "none");
        svg.setAttribute("stroke", "currentColor");
        svg.setAttribute("stroke-width", "2");
        svg.setAttribute("stroke-linecap", "round");
        svg.setAttribute("stroke-linejoin", "round");
        
        const path1 = document.createElementNS("http://www.w3.org/2000/svg", "path");
        path1.setAttribute("d", "M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z");
        
        const rect1 = document.createElementNS("http://www.w3.org/2000/svg", "rect");
        rect1.setAttribute("width", "4");
        rect1.setAttribute("height", "12");
        rect1.setAttribute("x", "2");
        rect1.setAttribute("y", "9");
        
        const circle1 = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        circle1.setAttribute("cx", "4");
        circle1.setAttribute("cy", "4");
        circle1.setAttribute("r", "2");
        
        svg.appendChild(path1);
        svg.appendChild(rect1);
        svg.appendChild(circle1);
        lnLink.appendChild(svg);
        
        // Assemble Card
        card.appendChild(leftWrap);
        card.appendChild(lnLink);
        
        modalSpeakersContainer.appendChild(card);
    });
    
    // 4. Open Modal Dialog
    if (talkModal) {
        talkModal.showModal();
    }
};

/**
 * Dialog light dismiss backdrop click fallback (For browser compatibility)
 * As required by the 'light-dismiss-a-dialog' modern web guidance
 */
function initDialogDismissFallback() {
    if (!talkModal) return;
    
    // Check if the browser does not support native closedBy
    if (!('closedBy' in HTMLDialogElement.prototype)) {
        talkModal.addEventListener('click', (event) => {
            // Target is the dialog element itself when clicking the backdrop
            if (event.target !== talkModal) return;
            
            // Validate bounding boundaries
            const rect = talkModal.getBoundingClientRect();
            const isClickInside = (
                rect.top <= event.clientY &&
                event.clientY <= rect.top + rect.height &&
                rect.left <= event.clientX &&
                event.clientX <= rect.left + rect.width
            );
            
            if (!isClickInside) {
                talkModal.close();
            }
        });
    }
}

/**
 * Accessibility card keys logic (Enter and Space keys)
 */
function initKeyboardCardControls() {
    const talkCards = document.querySelectorAll(".timeline-event.talk-event");
    talkCards.forEach(card => {
        card.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") {
                e.preventDefault(); // Stop page scrolling on Spacebar
                openTalkDetails(card.id);
            }
        });
    });
}

/**
 * Initialize Conference Live Countdown Timer
 */
function initCountdown(targetIsoDate) {
    const targetTime = new Date(targetIsoDate).getTime();
    
    if (isNaN(targetTime)) {
        console.warn("Invalid countdown date configured.");
        return;
    }
    
    function updateTimer() {
        const now = new Date().getTime();
        const difference = targetTime - now;
        
        if (difference <= 0) {
            // Event has started or completed
            clearInterval(timerInterval);
            const countdownWidget = document.getElementById("countdownWidget");
            if (countdownWidget) {
                // Update structure securely
                countdownWidget.replaceChildren();
                const badge = document.createElement("span");
                badge.className = "countdown-num";
                badge.style.color = "var(--gcp-green)";
                badge.textContent = "SUMMIT LIVE NOW";
                countdownWidget.appendChild(badge);
            }
            return;
        }
        
        // Time math calculations
        const days = Math.floor(difference / (1000 * 60 * 60 * 24));
        const hours = Math.floor((difference % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));
        const minutes = Math.floor((difference % (1000 * 60 * 60)) / (1000 * 60));
        const seconds = Math.floor((difference % (1000 * 60)) / 1000);
        
        // Securely write to DOM
        if (daysNum) daysNum.textContent = String(days).padStart(2, "0");
        if (hoursNum) hoursNum.textContent = String(hours).padStart(2, "0");
        if (minutesNum) minutesNum.textContent = String(minutes).padStart(2, "0");
        if (secondsNum) secondsNum.textContent = String(seconds).padStart(2, "0");
    }
    
    updateTimer(); // Initial call
    const timerInterval = setInterval(updateTimer, 1000);
}

/**
 * Dark/Light Mode Theme Configuration & Persistent Storage
 */
function initTheme() {
    const storedTheme = localStorage.getItem("theme");
    const osPrefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    
    // Choose theme
    let themeToApply = "dark"; // Default
    if (storedTheme) {
        themeToApply = storedTheme;
    } else if (!osPrefersDark) {
        themeToApply = "light";
    }
    
    // Set theme on HTML tag
    document.documentElement.setAttribute("data-theme", themeToApply);
    
    // Theme toggle button click listener
    if (themeToggleBtn) {
        themeToggleBtn.addEventListener("click", () => {
            const currentTheme = document.documentElement.getAttribute("data-theme");
            const newTheme = currentTheme === "dark" ? "light" : "dark";
            
            document.documentElement.setAttribute("data-theme", newTheme);
            localStorage.setItem("theme", newTheme);
        });
    }
}
