
async function loadRegistrations() {

    const registrationList = document.getElementById("registrationList");

    try {

        registrationList.innerHTML = "<p>Loading registrations...</p>";

        const response = await fetch("/api/admin/registrations");

        if (!response.ok) {
            throw new Error("Unable to load registrations.");
        }

        const data = await response.json();

        // API returns a direct array of companies
        const registrations = Array.isArray(data) ? data : data.registrations || [];

        // Calculate registration statistics
        const pending = registrations.filter(
            company => company.status === "pending"
        ).length;

        const approved = registrations.filter(
            company => company.status === "approved"
        ).length;

        const rejected = registrations.filter(
            company => company.status === "rejected"
        ).length;

        document.getElementById("pendingCount").textContent = pending;
        document.getElementById("approvedCount").textContent = approved;
        document.getElementById("rejectedCount").textContent = rejected;

        // Handle empty registrations
        if (registrations.length === 0) {

            registrationList.innerHTML =
                "<p>No company registrations found.</p>";

            return;
        }

        // Display company cards
        registrationList.innerHTML = registrations.map(company => `

            <div class="registration-card">

                <div class="registration-header">

                    <h3>${escapeHTML(company.company_name)}</h3>

                    <span class="status ${escapeHTML(company.status)}">
                        ${escapeHTML(company.status)}
                    </span>

                </div>

                <div class="company-details">

                    <p><strong>Owner:</strong>
                    ${escapeHTML(company.owner_name)}</p>

                    <p><strong>Email:</strong>
                    ${escapeHTML(company.email)}</p>

                    <p><strong>Phone:</strong>
                    ${escapeHTML(company.phone)}</p>

                    <p><strong>Registration No:</strong>
                    ${escapeHTML(company.registration_no)}</p>

                    <p><strong>Address:</strong>
                    ${escapeHTML(company.address)}</p>

                </div>

                ${company.status === "pending" ? `

                    <div class="registration-actions">

                        <button class="approve-btn"
                            onclick="updateStatus(${company.id}, 'approved')">
                            Approve
                        </button>

                        <button class="reject-btn"
                            onclick="updateStatus(${company.id}, 'rejected')">
                            Reject
                        </button>

                    </div>

                ` : ""}

            </div>

        `).join("");

    } catch (error) {

        registrationList.innerHTML =
            "<p>Unable to load registrations. Please try again.</p>";

        console.error("Registration loading error:", error);
    }
}


// Update company registration status
async function updateStatus(userId, newStatus) {

    const action = newStatus === "approved" ? "approve" : "reject";

    if (!confirm(`Are you sure you want to ${action} this company?`)) {
        return;
    }

    try {

        const response = await fetch(
            `/api/admin/registration/${userId}/status`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    status: newStatus
                })
            }
        );

        const result = await response.json();

        if (!response.ok) {
            alert(result.error || "Unable to update registration.");
            return;
        }

        alert(result.message);

        loadRegistrations();

    } catch (error) {

        alert("Something went wrong while updating the registration.");
        console.error(error);
    }
}


// Escape user-entered text
function escapeHTML(value) {

    const div = document.createElement("div");
    div.textContent = value ?? "";
    return div.innerHTML;
}


// Load registrations on page opening
loadRegistrations();
