
document.addEventListener("DOMContentLoaded", function () {

    const projectsList = document.getElementById("projectsList");
    const projectCount = document.getElementById("projectCount");


    async function loadProjects() {

        try {

            const response = await fetch("/api/admin/projects", {
                cache: "no-store"
            });

            if (!response.ok) {
                throw new Error("Unable to fetch projects.");
            }

            const projects = await response.json();

            projectCount.textContent = projects.length + " Projects";

            if (projects.length === 0) {

                projectsList.innerHTML = `
                    <div class="empty-message">
                        <h3>No Projects Yet</h3>
                        <p>Create your first project using the form above.</p>
                    </div>
                `;

                return;
            }

            projectsList.innerHTML = "";

            projects.forEach(function (project) {

                const projectCard = document.createElement("div");
                projectCard.className = "project-card";

                const budget = Number(project.budget).toLocaleString("en-IN");

                projectCard.innerHTML = `
                    <div class="project-card-header">

                        <div>
                            <h3>${escapeHTML(project.project_title)}</h3>
                            <span class="project-id">Project ID: ${project.id}</span>
                        </div>

                        <span class="project-status">
                            ${escapeHTML(project.status)}
                        </span>

                    </div>

                    <p class="project-description">
                        ${escapeHTML(project.description)}
                    </p>

                    <div class="project-details">

                        <div>
                            <span>Location</span>
                            <strong>${escapeHTML(project.location)}</strong>
                        </div>

                        <div>
                            <span>Estimated Budget</span>
                            <strong>₹${budget}</strong>
                        </div>

                        <div>
                            <span>Duration</span>
                            <strong>${project.duration_days} Days</strong>
                        </div>

                    </div>

                    <div class="project-requirements">
                        <strong>Technical Requirements</strong>
                        <p>${escapeHTML(project.requirements || "Not specified")}</p>
                    </div>
                `;

                if (project.status === "published") {

                    const closeButton = document.createElement("button");

                    closeButton.type = "button";
                    closeButton.className = "close-project-btn";
                    closeButton.textContent = "Close Project";

                    closeButton.addEventListener("click", function () {
                        closeProject(project.id, closeButton);
                    });

                    projectCard.appendChild(closeButton);

                }

                projectsList.appendChild(projectCard);

            });

        } catch (error) {

            projectsList.innerHTML = `
                <div class="error-message">
                    Unable to load projects. Please refresh the page.
                </div>
            `;

            projectCount.textContent = "Error";

            console.error(error);

        }

    }


    async function closeProject(projectId, button) {

        const confirmed = confirm(
            "Are you sure you want to close this project? Companies will no longer be able to view or submit proposals for it."
        );

        if (!confirmed) {
            return;
        }

        button.disabled = true;
        button.textContent = "Closing...";

        try {

            const response = await fetch(
                "/api/admin/projects/" + projectId + "/close",
                {
                    method: "POST"
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Unable to close project.");
            }

            alert("Project closed successfully.");

            loadProjects();

        } catch (error) {

            alert(error.message);

            button.disabled = false;
            button.textContent = "Close Project";

        }

    }


    function escapeHTML(value) {

        return String(value ?? "").replace(/[&<>"']/g, function (character) {

            const entities = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;"
            };

            return entities[character];

        });

    }


    loadProjects();

});
