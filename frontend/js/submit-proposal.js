
document.addEventListener("DOMContentLoaded", function () {

    const projectDetails = document.getElementById("projectDetails");
    const proposalForm = document.getElementById("proposalForm");

    const urlParams = new URLSearchParams(window.location.search);
    const projectId = urlParams.get("project_id");

    let projectLoaded = false;


    // ---------------- POPUP FUNCTION ----------------

    function showPopup(type, title, description) {

        const oldPopup = document.querySelector(".popup-overlay");

        if (oldPopup) {
            oldPopup.remove();
        }

        const overlay = document.createElement("div");
        overlay.className = "popup-overlay";

        const popup = document.createElement("div");
        popup.className = "popup-box " + type;

        const icon = document.createElement("div");
        icon.className = "popup-icon";
        icon.textContent = type === "success" ? "✓" : "!";

        const heading = document.createElement("h2");
        heading.textContent = title;

        const text = document.createElement("p");
        text.textContent = description;

        const button = document.createElement("button");
        button.className = "popup-button";

        if (type === "success") {

            button.textContent = "Go to Dashboard";

            button.addEventListener("click", function () {
                window.location.href = "/company-dashboard";
            });

        } else {

            button.textContent = "Close";

            button.addEventListener("click", function () {
                overlay.remove();
            });

        }

        popup.appendChild(icon);
        popup.appendChild(heading);
        popup.appendChild(text);
        popup.appendChild(button);

        overlay.appendChild(popup);
        document.body.appendChild(overlay);

        if (type === "error") {

            overlay.addEventListener("click", function (event) {

                if (event.target === overlay) {
                    overlay.remove();
                }

            });

        }

    }


    // ---------------- LOAD SELECTED PROJECT ----------------

    async function loadSelectedProject() {

        if (!projectId || !/^\d+$/.test(projectId)) {

            projectDetails.textContent = "Invalid project selection.";
            return;

        }

        try {

            const response = await fetch(
                "/api/company/project/" + encodeURIComponent(projectId)
            );

            const project = await response.json();

            if (!response.ok) {
                throw new Error(project.error || "Unable to load project.");
            }

            projectDetails.innerHTML = "";

            const title = document.createElement("h3");
            title.textContent = project.project_title;

            const description = document.createElement("p");
            description.textContent = "Description: " + project.description;

            const location = document.createElement("p");
            location.textContent = "Location: " + project.location;

            const budget = document.createElement("p");
            budget.textContent = "Maximum Budget: ₹" +
                Number(project.budget).toLocaleString("en-IN");

            const duration = document.createElement("p");
            duration.textContent = "Expected Duration: " +
                project.duration_days + " days";

            projectDetails.appendChild(title);
            projectDetails.appendChild(description);
            projectDetails.appendChild(location);
            projectDetails.appendChild(budget);
            projectDetails.appendChild(duration);

            if (project.requirements) {

                const requirements = document.createElement("p");
                requirements.textContent =
                    "Requirements: " + project.requirements;

                projectDetails.appendChild(requirements);

            }

            projectLoaded = true;

        } catch (error) {

            console.error("Project loading error:", error);

            projectDetails.textContent = error.message;

        }

    }


    // ---------------- SUBMIT PROPOSAL ----------------

    proposalForm.addEventListener("submit", async function (event) {

        event.preventDefault();

        if (!projectLoaded) {

            showPopup(
                "error",
                "Project Not Loaded",
                "Please wait for the project details to load and try again."
            );

            return;

        }

        const submitButton = proposalForm.querySelector(
            'button[type="submit"]'
        );

        const formData = {

            project_id: projectId,

            quoted_cost:
                document.getElementById("quotedCost").value,

            duration:
                document.getElementById("duration").value,

            technical_approach:
                document.getElementById("technicalApproach").value.trim(),

            specifications:
                document.getElementById("specifications").value.trim(),

            mandatory_compliance:
                document.getElementById("mandatoryCompliance").value === "yes"
                    ? 1
                    : 0,

            experience:
                document.getElementById("experience").value.trim(),

            additional_details:
                document.getElementById("additionalDetails").value.trim()

        };


        try {

            submitButton.disabled = true;
            submitButton.textContent = "Submitting...";

            const response = await fetch("/api/company/proposals", {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(formData)

            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.error || "Unable to submit proposal."
                );
            }

            proposalForm.reset();

            submitButton.disabled = true;
            submitButton.textContent = "Proposal Submitted";

            showPopup(
                "success",
                "Proposal Submitted Successfully!",
                "Your proposal has been submitted and is now awaiting review by the District Authority."
            );


        } catch (error) {

            console.error("Proposal submission error:", error);

            submitButton.disabled = false;
            submitButton.textContent = "Submit Proposal";

            showPopup(
                "error",
                "Submission Failed",
                error.message
            );

        }

    });


    // Load project when page opens
    loadSelectedProject();

});
