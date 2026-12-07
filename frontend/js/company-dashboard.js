
document.addEventListener("DOMContentLoaded", function () {

    const projectsList = document.getElementById("availableProjectsList");
    const proposalsList = document.getElementById("myProposalsList");

    const projectCount = document.getElementById("projectCount");
    const availableProjectsStat = document.getElementById("availableProjects");

    const submittedProposalsStat = document.getElementById("submittedProposals");
    const selectedProposalsStat = document.getElementById("selectedProposals");


    // ---------------- LOAD AVAILABLE PROJECTS ----------------

    async function loadProjects() {

        try {

            const response = await fetch("/api/company/projects", {
                cache: "no-store"
            });

            if (!response.ok) {
                throw new Error("Unable to load projects.");
            }

            const projects = await response.json();

            projectCount.textContent = projects.length + " Projects";
            availableProjectsStat.textContent = projects.length;

            if (projects.length === 0) {

                projectsList.innerHTML = `
                    <div class="empty-projects">
                        <h3>No Projects Available</h3>
                        <p>There are currently no published projects.</p>
                    </div>
                `;

                return;
            }

            projectsList.innerHTML = "";

            projects.forEach(function (project) {

                const card = document.createElement("div");
                card.className = "available-project-card";

                const title = document.createElement("h3");
                title.textContent = project.project_title;

                const description = document.createElement("p");
                description.textContent = project.description;

                const location = document.createElement("p");
                location.textContent = "Location: " + project.location;

                const budget = document.createElement("p");
                budget.textContent = "Budget: ₹" +
                    Number(project.budget).toLocaleString("en-IN");

                const duration = document.createElement("p");
                duration.textContent = "Duration: " +
                    project.duration_days + " days";

                card.append(title, description, location, budget, duration);

                if (project.requirements) {

                    const requirements = document.createElement("p");
                    requirements.textContent =
                        "Requirements: " + project.requirements;

                    card.appendChild(requirements);
                }

                const submitButton = document.createElement("button");

                submitButton.textContent = "Submit Proposal";
                submitButton.className = "project-submit-btn";
                submitButton.type = "button";

                submitButton.addEventListener("click", function () {

                    window.location.href =
                        "/submit-proposal.html?project_id=" +
                        encodeURIComponent(project.id);

                });

                card.appendChild(submitButton);
                projectsList.appendChild(card);

            });

        } catch (error) {

            console.error("Project loading error:", error);

            projectCount.textContent = "Unavailable";
            availableProjectsStat.textContent = "0";

            projectsList.innerHTML = `
                <div class="empty-projects">
                    <h3>Unable to Load Projects</h3>
                    <p>Please refresh the page and try again.</p>
                </div>
            `;

        }

    }


    // ---------------- LOAD COMPANY PROPOSALS ----------------

    async function loadMyProposals() {

        try {

            const response = await fetch("/api/company/proposals", {
                cache: "no-store"
            });

            if (!response.ok) {
                throw new Error("Unable to load proposals.");
            }

            const proposals = await response.json();

            // Update total submitted proposals
            if (submittedProposalsStat) {
                submittedProposalsStat.textContent = proposals.length;
            }

            // Count approved proposals
            if (selectedProposalsStat) {

                const approvedCount = proposals.filter(function (proposal) {
                    return proposal.status &&
                        proposal.status.toLowerCase() === "approved";
                }).length;

                selectedProposalsStat.textContent = approvedCount;
            }

            proposalsList.innerHTML = "";

            if (proposals.length === 0) {

                proposalsList.innerHTML = `
                    <div class="empty-projects">
                        <h3>No Proposals Submitted</h3>
                        <p>You have not submitted any proposals yet.</p>
                    </div>
                `;

                return;
            }

            proposals.forEach(function (proposal) {

                const card = document.createElement("div");
                card.className = "available-project-card";

                const title = document.createElement("h3");
                title.textContent = proposal.project_title;

                const location = document.createElement("p");
                location.textContent = "Location: " + proposal.location;

                const cost = document.createElement("p");
                cost.textContent = "Quoted Cost: ₹" +
                    Number(proposal.quoted_cost).toLocaleString("en-IN");

                const duration = document.createElement("p");
                duration.textContent =
                    "Proposed Duration: " + proposal.duration_days + " days";

                const submittedDate = document.createElement("p");

                const date = proposal.created_at
                    ? new Date(proposal.created_at).toLocaleDateString("en-IN")
                    : "Not available";

                submittedDate.textContent = "Submission Date: " + date;

                const status = document.createElement("p");

                const currentStatus = (proposal.status || "submitted").toLowerCase();

                let statusLabel = "Submitted";

                if (currentStatus === "approved") {
                    statusLabel = "Approved";
                } else if (currentStatus === "rejected") {
                    statusLabel = "Rejected";
                }

                status.textContent = "Proposal Status: " + statusLabel;
                status.className = "proposal-status " + currentStatus;

                card.append(
                    title,
                    location,
                    cost,
                    duration,
                    submittedDate,
                    status
                );

                proposalsList.appendChild(card);

            });

        } catch (error) {

            console.error("Proposal loading error:", error);

            if (submittedProposalsStat) {
                submittedProposalsStat.textContent = "—";
            }

            if (selectedProposalsStat) {
                selectedProposalsStat.textContent = "—";
            }

            proposalsList.innerHTML = `
                <div class="empty-projects">
                    <h3>Unable to Load Proposals</h3>
                    <p>Please refresh the page and try again.</p>
                </div>
            `;

        }

    }


    // Load both sections
    loadProjects();
    loadMyProposals();

});
