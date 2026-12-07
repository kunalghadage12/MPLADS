
document.addEventListener("DOMContentLoaded", function () {

    const proposalsList = document.getElementById("proposalsList");

    const totalProposals = document.getElementById("totalProposals");
    const pendingProposals = document.getElementById("pendingProposals");
    const approvedProposals = document.getElementById("approvedProposals");
    const rejectedProposals = document.getElementById("rejectedProposals");


    // ---------------- HELPER FUNCTIONS ----------------

    function createElement(tag, className, text) {

        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text !== undefined && text !== null) {
            element.textContent = text;
        }

        return element;
    }


    function formatCurrency(amount) {

        if (amount === null || amount === undefined || amount === "") {
            return "Not available";
        }

        return "₹" + Number(amount).toLocaleString("en-IN");
    }


    function formatPercentage(value) {

        if (value === null || value === undefined || !Number.isFinite(Number(value))) {
            return "Not available";
        }

        return Number(value).toFixed(2) + "%";
    }


    function isTrue(value) {

        return value === true ||
            value === 1 ||
            String(value).toLowerCase() === "true" ||
            String(value).toLowerCase() === "yes" ||
            String(value).toLowerCase() === "detected";
    }


    function addInfo(section, label, value) {

        section.appendChild(
            createElement(
                "p",
                "",
                label + ": " +
                (value !== null && value !== undefined && value !== ""
                    ? value
                    : "Not provided")
            )
        );
    }


    function addAIInfo(section, label, value) {

        section.appendChild(
            createElement(
                "p",
                "ai-info-item",
                label + ": " +
                (value !== null && value !== undefined && value !== ""
                    ? value
                    : "Not available")
            )
        );
    }


    // ---------------- HUMAN-READABLE AI EXPLANATION ----------------

    function createAIExplanation(ai, proposal) {

        const explanation = createElement("div", "ai-human-explanation");

        const reviewRequired = isTrue(ai.review_required);

        const summary = createElement(
            "div",
            reviewRequired
                ? "ai-summary-box review-needed"
                : "ai-summary-box no-review-needed"
        );

        summary.appendChild(
            createElement(
                "h4",
                "",
                reviewRequired
                    ? "Why does this proposal need review?"
                    : "No major review signals detected"
            )
        );

        summary.appendChild(
            createElement(
                "p",
                "",
                reviewRequired
                    ? "The AI system has identified one or more unusual characteristics in this proposal. The Admin should examine the findings below before making a decision."
                    : "The AI system has not identified any major review signals in this proposal. Normal administrative verification is still required."
            )
        );

        explanation.appendChild(summary);


        // Individual findings

        const reasonsSection = createElement(
            "div",
            "ai-explanation-reasons"
        );

        reasonsSection.appendChild(
            createElement("h4", "", "Findings from AI Analysis")
        );

        let findingCount = 0;

        const reviewReasons = String(ai.review_reasons || "").toLowerCase();


        // Cost analysis

        if (isTrue(ai.cost_anomaly)) {

            findingCount++;

            const costCard = createElement(
                "div",
                "ai-explanation-card"
            );

            costCard.appendChild(
                createElement("h5", "", "Unusual Quotation")
            );

            const quotedCost = Number(proposal.quoted_cost);
            const historicalCost = Number(ai.historical_median_cost_inr);
            const difference = Number(ai.cost_difference_pct);

            let costExplanation =
                "The quoted cost differs from the available historical cost comparison.";

            if (
                Number.isFinite(quotedCost) &&
                Number.isFinite(historicalCost) &&
                historicalCost > 0 &&
                Number.isFinite(difference)
            ) {

                const direction = difference < 0 ? "lower" : "higher";

                costExplanation =
                    "The company quoted " +
                    formatCurrency(quotedCost) +
                    ", which is " +
                    Math.abs(difference).toFixed(2) +
                    "% " +
                    direction +
                    " than the historical median cost of " +
                    formatCurrency(historicalCost) +
                    ".";
            }

            costCard.appendChild(
                createElement("p", "", costExplanation)
            );

            costCard.appendChild(
                createElement(
                    "p",
                    "ai-explanation-note",
                    "This difference may indicate an unusually low or high quotation. The Admin should check whether the proposed amount is sufficient to complete the project requirements."
                )
            );

            reasonsSection.appendChild(costCard);
        }


        // Same-project comparison

        if (
            reviewReasons.includes("median bid") ||
            reviewReasons.includes("same-project") ||
            reviewReasons.includes("same project")
        ) {

            findingCount++;

            const projectCostCard = createElement(
                "div",
                "ai-explanation-card"
            );

            projectCostCard.appendChild(
                createElement("h5", "", "Difference from Other Bids")
            );

            projectCostCard.appendChild(
                createElement(
                    "p",
                    "",
                    "This quotation is significantly different from the median quotation submitted by other companies for the same project."
                )
            );

            projectCostCard.appendChild(
                createElement(
                    "p",
                    "ai-explanation-note",
                    "The Admin should compare the prices, materials, specifications and scope of work offered by the companies."
                )
            );

            reasonsSection.appendChild(projectCostCard);
        }


        // Duplicate detection

        if (isTrue(ai.duplicate_candidate)) {

            findingCount++;

            const duplicateCard = createElement(
                "div",
                "ai-explanation-card"
            );

            duplicateCard.appendChild(
                createElement("h5", "", "Possible Duplicate Proposal")
            );

            duplicateCard.appendChild(
                createElement(
                    "p",
                    "",
                    "The system has found similarities between this proposal and another proposal."
                )
            );

            if (ai.duplicate_reason) {

                duplicateCard.appendChild(
                    createElement(
                        "p",
                        "ai-explanation-note",
                        "Detected similarity: " + ai.duplicate_reason
                    )
                );
            }

            duplicateCard.appendChild(
                createElement(
                    "p",
                    "ai-explanation-note",
                    "The Admin should compare the company details, quotations and technical specifications to determine whether the similarity is justified."
                )
            );

            reasonsSection.appendChild(duplicateCard);
        }


        // Machine learning

        if (isTrue(ai.ml_anomaly)) {

            findingCount++;

            const mlCard = createElement(
                "div",
                "ai-explanation-card"
            );

            mlCard.appendChild(
                createElement("h5", "", "Unusual Proposal Pattern")
            );

            mlCard.appendChild(
                createElement(
                    "p",
                    "",
                    "The Isolation Forest machine learning model identified an unusual combination of characteristics in this proposal compared with patterns learned during training."
                )
            );

            mlCard.appendChild(
                createElement(
                    "p",
                    "ai-explanation-note",
                    "This is an additional warning signal. It does not independently establish fraud or wrongdoing."
                )
            );

            reasonsSection.appendChild(mlCard);
        }


        // Other review signals

        if (findingCount === 0 && reviewRequired) {

            reasonsSection.appendChild(
                createElement(
                    "p",
                    "",
                    "The system has marked this proposal for additional review. Examine the detailed AI results below to understand the reason."
                )
            );
        }

        if (findingCount === 0 && !reviewRequired) {

            reasonsSection.appendChild(
                createElement(
                    "p",
                    "",
                    "No major cost, duplicate or machine learning warning was identified."
                )
            );
        }

        explanation.appendChild(reasonsSection);


        // Admin verification checklist

        const verificationSection = createElement(
            "div",
            "ai-verification-section"
        );

        verificationSection.appendChild(
            createElement("h4", "", "What should the Admin verify?")
        );

        const checks = [];

        if (isTrue(ai.cost_anomaly)) {

            checks.push(
                "Check whether the quoted price is realistic for completing the project."
            );

            checks.push(
                "Verify the materials, specifications, warranty and delivery conditions included in the quotation."
            );
        }

        if (isTrue(ai.duplicate_candidate)) {

            checks.push(
                "Compare this proposal with the similar proposal identified by the system."
            );
        }

        if (isTrue(ai.ml_anomaly)) {

            checks.push(
                "Examine the proposal for unusual combinations of cost, duration and technical characteristics."
            );
        }

        checks.push(
            "Verify company documents, eligibility and mandatory project requirements."
        );

        checks.push(
            "Check supporting documents and applicable procurement rules before making a final decision."
        );

        const checkList = createElement("ul", "");

        checks.forEach(function (check) {

            checkList.appendChild(
                createElement("li", "", check)
            );

        });

        verificationSection.appendChild(checkList);

        explanation.appendChild(verificationSection);


        // Recommendation explanation

        const rankingSection = createElement(
            "div",
            "ai-ranking-explanation"
        );

        rankingSection.appendChild(
            createElement("h4", "", "Understanding the Recommendation")
        );

        addAIInfo(
            rankingSection,
            "Recommendation Score",
            ai.recommendation_score
        );

        addAIInfo(
            rankingSection,
            "Rank Within Project",
            ai.rank_within_project
        );

        rankingSection.appendChild(
            createElement(
                "p",
                "ai-explanation-note",
                "The recommendation score compares eligible proposals based on the system's ranking criteria. It is not a fraud score or a risk score. A proposal can rank highly and still require additional review."
            )
        );

        explanation.appendChild(rankingSection);


        // Disclaimer

        explanation.appendChild(
            createElement(
                "p",
                "ai-disclaimer",
                "Important: AI findings are review signals only, not proof of fraud. The District Authority must verify the findings and make the final decision."
            )
        );

        return explanation;
    }


    // ---------------- DETAILED TECHNICAL AI RESULTS ----------------

    function createTechnicalDetails(ai) {

        const details = document.createElement("details");
        details.className = "ai-technical-details";

        details.appendChild(
            createElement(
                "summary",
                "",
                "View Detailed AI Analysis"
            )
        );

        const content = createElement(
            "div",
            "ai-technical-content"
        );

        content.appendChild(
            createElement("h5", "", "General Results")
        );

        addAIInfo(content, "Recommendation Status", ai.recommendation_status);
        addAIInfo(content, "Review Status", ai.review_status);
        addAIInfo(
            content,
            "Review Required",
            isTrue(ai.review_required) ? "Yes" : "No"
        );


        content.appendChild(
            createElement("h5", "", "Cost Analysis")
        );

        addAIInfo(
            content,
            "Historical Median Cost",
            formatCurrency(ai.historical_median_cost_inr)
        );

        addAIInfo(
            content,
            "Cost Difference",
            formatPercentage(ai.cost_difference_pct)
        );

        addAIInfo(content, "Cost Risk Level", ai.cost_risk_level);

        addAIInfo(
            content,
            "Cost Anomaly",
            isTrue(ai.cost_anomaly) ? "Detected" : "Not detected"
        );

        addAIInfo(content, "Cost Flag Reason", ai.cost_flag_reason);


        content.appendChild(
            createElement("h5", "", "Duplicate Detection")
        );

        addAIInfo(
            content,
            "Duplicate Candidate",
            isTrue(ai.duplicate_candidate) ? "Yes" : "No"
        );

        addAIInfo(content, "Duplicate Reason", ai.duplicate_reason);


        content.appendChild(
            createElement("h5", "", "Machine Learning Analysis")
        );

        addAIInfo(content, "Isolation Forest Result", ai.isolation_forest_flag);

        addAIInfo(
            content,
            "ML Anomaly",
            isTrue(ai.ml_anomaly) ? "Detected" : "Not detected"
        );

        addAIInfo(content, "Anomaly Score", ai.anomaly_score);


        content.appendChild(
            createElement("h5", "", "Eligibility and Recommendation")
        );

        addAIInfo(
            content,
            "Eligible",
            isTrue(ai.eligible) ? "Yes" : "No"
        );

        addAIInfo(content, "Recommendation Score", ai.recommendation_score);
        addAIInfo(content, "Rank Within Project", ai.rank_within_project);
        addAIInfo(content, "Recommendation Note", ai.recommendation_note);


        content.appendChild(
            createElement("h5", "", "Original Review Reasons")
        );

        addAIInfo(content, "Review Reasons", ai.review_reasons);

        details.appendChild(content);

        return details;
    }


    // ---------------- AI ANALYSIS SECTION ----------------

    function createAISection(ai, proposal) {

        const section = createElement(
            "div",
            "proposal-info-section ai-analysis-section"
        );

        section.appendChild(
            createElement("h4", "", "AI Analysis Results")
        );

        if (!ai) {

            section.appendChild(
                createElement(
                    "p",
                    "ai-error",
                    "AI analysis is currently unavailable."
                )
            );

            return section;
        }

        section.appendChild(
            createAIExplanation(ai, proposal)
        );

        section.appendChild(
            createTechnicalDetails(ai)
        );

        return section;
    }


    // ---------------- CREATE PROPOSAL CARD ----------------

    function createProposalCard(proposal, ai) {

        const card = createElement("div", "proposal-card");

        const heading = createElement(
            "h3",
            "proposal-project-title",
            proposal.company_name || "Company Proposal"
        );

        const status = createElement(
            "span",
            "proposal-status",
            String(proposal.status || "submitted").toUpperCase()
        );

        const companySection = createElement(
            "div",
            "proposal-info-section"
        );

        companySection.appendChild(
            createElement("h4", "", "Company Details")
        );

        addInfo(companySection, "Company", proposal.company_name);
        addInfo(companySection, "Owner", proposal.owner_name);
        addInfo(companySection, "Email", proposal.email);
        addInfo(companySection, "Phone", proposal.phone);
        addInfo(companySection, "Registration No", proposal.registration_no);


        const offerSection = createElement(
            "div",
            "proposal-info-section"
        );

        offerSection.appendChild(
            createElement("h4", "", "Proposal Details")
        );

        addInfo(
            offerSection,
            "Quoted Cost",
            formatCurrency(proposal.quoted_cost)
        );

        addInfo(
            offerSection,
            "Duration",
            proposal.duration_days + " days"
        );

        addInfo(
            offerSection,
            "Technical Approach",
            proposal.technical_approach
        );

        addInfo(
            offerSection,
            "Technical Specifications",
            proposal.specifications
        );

        const complianceText =
            Number(proposal.mandatory_compliance) === 1
                ? "Yes"
                : Number(proposal.mandatory_compliance) === 0
                    ? "No"
                    : "Not provided";

        addInfo(offerSection, "Mandatory Compliance", complianceText);
        addInfo(offerSection, "Company Experience", proposal.experience);
        addInfo(offerSection, "Additional Details", proposal.additional_details);


        const aiSection = createAISection(ai, proposal);


        // Approval and rejection buttons

        const actionSection = createElement(
            "div",
            "proposal-action-buttons"
        );

        if (proposal.status === "submitted") {

            const approveButton = createElement(
                "button",
                "proposal-approve-btn",
                "Approve Proposal"
            );

            approveButton.type = "button";
            approveButton.dataset.proposalId = proposal.proposal_id;
            approveButton.dataset.status = "approved";

            const rejectButton = createElement(
                "button",
                "proposal-reject-btn",
                "Reject Proposal"
            );

            rejectButton.type = "button";
            rejectButton.dataset.proposalId = proposal.proposal_id;
            rejectButton.dataset.status = "rejected";

            actionSection.appendChild(approveButton);
            actionSection.appendChild(rejectButton);
        }


        // Delete button

        const deleteButton = createElement(
            "button",
            "proposal-delete-btn",
            "Delete Proposal"
        );

        deleteButton.type = "button";
        deleteButton.dataset.proposalId = proposal.proposal_id;


        card.appendChild(heading);
        card.appendChild(status);
        card.appendChild(companySection);
        card.appendChild(offerSection);
        card.appendChild(aiSection);

        if (proposal.status === "submitted") {
            card.appendChild(actionSection);
        }

        card.appendChild(deleteButton);

        return card;
    }


    // ---------------- GROUP PROPOSALS BY PROJECT ----------------

    function groupProposalsByProject(proposals) {

        const groups = new Map();

        proposals.forEach(function (proposal) {

            const projectKey =
                proposal.project_id !== null &&
                proposal.project_id !== undefined
                    ? String(proposal.project_id)
                    : "unknown-" + String(proposal.project_title || "project");

            if (!groups.has(projectKey)) {

                groups.set(projectKey, {
                    project_id: proposal.project_id,
                    project_title: proposal.project_title,
                    project_category: proposal.project_category,
                    location: proposal.location,
                    project_budget: proposal.project_budget,
                    proposals: []
                });
            }

            groups.get(projectKey).proposals.push(proposal);

        });

        return Array.from(groups.values());
    }


    // ---------------- CREATE PROJECT GROUP ----------------

    function createProjectGroup(project, aiMap, index) {

        const projectDetails = document.createElement("details");
        projectDetails.className = "project-proposal-group";

        // Open the first project by default

        if (index === 0) {
            projectDetails.open = true;
        }

        const summary = createElement(
            "summary",
            "project-group-summary"
        );

        const headingArea = createElement(
            "div",
            "project-group-heading"
        );

        headingArea.appendChild(
            createElement(
                "h3",
                "",
                project.project_title || "Untitled Project"
            )
        );

        const meta = createElement(
            "p",
            "",
            (project.location || "Location not available") +
            " | " +
            project.proposals.length +
            (project.proposals.length === 1 ? " Proposal" : " Proposals")
        );

        headingArea.appendChild(meta);

        const budget = createElement(
            "span",
            "project-group-budget",
            "Budget: " + formatCurrency(project.project_budget)
        );

        summary.appendChild(headingArea);
        summary.appendChild(budget);

        projectDetails.appendChild(summary);


        // Project information

        const projectInfo = createElement(
            "div",
            "project-group-info"
        );

        addInfo(
            projectInfo,
            "Project Category",
            project.project_category || "Not specified"
        );

        addInfo(
            projectInfo,
            "Project Location",
            project.location
        );

        addInfo(
            projectInfo,
            "Project Budget",
            formatCurrency(project.project_budget)
        );

        projectDetails.appendChild(projectInfo);


        // Proposal list for this project

        const proposalCards = createElement(
            "div",
            "project-group-proposals"
        );

        project.proposals.forEach(function (proposal) {

            const ai = aiMap.get(Number(proposal.proposal_id));

            proposalCards.appendChild(
                createProposalCard(proposal, ai)
            );

        });

        projectDetails.appendChild(proposalCards);

        return projectDetails;
    }


    // ---------------- UPDATE PROPOSAL STATUS ----------------

    async function updateProposalStatus(proposalId, newStatus, button) {

        const action = newStatus === "approved" ? "approve" : "reject";

        let confirmationMessage =
            "Are you sure you want to " + action + " this proposal?";

        if (newStatus === "approved") {

            confirmationMessage +=
                "\n\nApproving this proposal will automatically reject the other submitted proposals for the same project and close that project.";
        }

        const confirmed = confirm(confirmationMessage);

        if (!confirmed) {
            return;
        }

        button.disabled = true;
        button.textContent = "Updating...";

        try {

            const response = await fetch(
                "/api/admin/proposals/" +
                encodeURIComponent(proposalId) +
                "/status",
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
                throw new Error(result.error || "Unable to update proposal.");
            }

            alert(
                result.message ||
                "Proposal " + newStatus + " successfully."
            );

            loadProposals();

        } catch (error) {

            console.error("Proposal status error:", error);

            alert(error.message);

            button.disabled = false;

            button.textContent =
                newStatus === "approved"
                    ? "Approve Proposal"
                    : "Reject Proposal";
        }
    }


    // ---------------- DELETE PROPOSAL ----------------

    async function deleteProposal(proposalId, button) {

        const confirmed = confirm(
            "Are you sure you want to permanently delete this proposal?\n\n" +
            "This action cannot be undone.\n\n" +
            "The company account and project will not be deleted."
        );

        if (!confirmed) {
            return;
        }

        button.disabled = true;
        button.textContent = "Deleting...";

        try {

            const response = await fetch(
                "/api/admin/proposals/" + encodeURIComponent(proposalId),
                {
                    method: "DELETE"
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Unable to delete proposal.");
            }

            alert("Proposal deleted successfully.");

            loadProposals();

        } catch (error) {

            console.error("Delete proposal error:", error);

            alert(error.message);

            button.disabled = false;
            button.textContent = "Delete Proposal";
        }
    }


    // ---------------- HANDLE BUTTON CLICKS ----------------

    proposalsList.addEventListener("click", function (event) {

        const approveButton = event.target.closest(".proposal-approve-btn");
        const rejectButton = event.target.closest(".proposal-reject-btn");
        const deleteButton = event.target.closest(".proposal-delete-btn");

        if (approveButton || rejectButton) {

            const button = approveButton || rejectButton;

            updateProposalStatus(
                button.dataset.proposalId,
                button.dataset.status,
                button
            );

            return;
        }

        if (deleteButton) {

            deleteProposal(
                deleteButton.dataset.proposalId,
                deleteButton
            );
        }
    });


    // ---------------- LOAD PROPOSALS AND AI RESULTS ----------------

    async function loadProposals() {

        proposalsList.innerHTML = "";

        proposalsList.appendChild(
            createElement("p", "loading-message", "Loading proposals...")
        );

        try {

            const responses = await Promise.all([
                fetch("/api/admin/proposals", { cache: "no-store" }),
                fetch("/api/admin/ai-analysis", { cache: "no-store" })
            ]);

            const proposalResponse = responses[0];
            const aiResponse = responses[1];

            if (!proposalResponse.ok) {
                throw new Error(
                    "Unable to load proposals. Please check Admin login."
                );
            }

            const proposals = await proposalResponse.json();

            let aiResults = [];

            if (aiResponse.ok) {

                aiResults = await aiResponse.json();

                if (!Array.isArray(aiResults)) {
                    console.error("Invalid AI analysis response:", aiResults);
                    aiResults = [];
                }

            } else {

                console.error(
                    "AI analysis API error:",
                    await aiResponse.text()
                );
            }


            // Match AI results with proposals

            const aiMap = new Map();

            aiResults.forEach(function (result) {

                aiMap.set(
                    Number(result.proposal_id),
                    result
                );

            });


            // Update statistics

            totalProposals.textContent = proposals.length;

            pendingProposals.textContent =
                proposals.filter(p => p.status === "submitted").length;

            approvedProposals.textContent =
                proposals.filter(p => p.status === "approved").length;

            rejectedProposals.textContent =
                proposals.filter(p => p.status === "rejected").length;


            proposalsList.innerHTML = "";

            if (proposals.length === 0) {

                proposalsList.appendChild(
                    createElement(
                        "p",
                        "empty-message",
                        "No proposals have been submitted yet."
                    )
                );

                return;
            }


            // Group proposals by project

            const projectGroups = groupProposalsByProject(proposals);


            // Display each project separately

            projectGroups.forEach(function (project, index) {

                const group = createProjectGroup(
                    project,
                    aiMap,
                    index
                );

                proposalsList.appendChild(group);

            });

        } catch (error) {

            console.error(error);

            proposalsList.innerHTML = "";

            proposalsList.appendChild(
                createElement("p", "error-message", error.message)
            );
        }
    }


    loadProposals();

});
