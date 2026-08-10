// Photography Audition 2026 - Premium JavaScript Interactions

document.addEventListener("DOMContentLoaded", function () {
    // 1. Hide Loading Overlay once loaded
    const loader = document.getElementById("loading-overlay");
    if (loader) {
        setTimeout(() => {
            loader.style.opacity = 0;
            setTimeout(() => {
                loader.style.display = "none";
            }, 300);
        }, 150);
    }

    // 2. Show Loading Overlay on Form Submissions
    const forms = document.querySelectorAll("form");
    forms.forEach(form => {
        // Exclude forms with target="_blank"
        if (form.getAttribute("target") !== "_blank" && !form.classList.contains("no-loader")) {
            form.addEventListener("submit", function () {
                if (loader) {
                    loader.style.display = "flex";
                    loader.style.opacity = 1;
                }
            });
        }
    });

    // 3. Auto-dismiss Alert Messages after 5 seconds
    const alerts = document.querySelectorAll(".alert-dismissible");
    alerts.forEach(alert => {
        setTimeout(() => {
            if (typeof bootstrap !== 'undefined' && bootstrap.Alert) {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            } else {
                alert.style.transition = "opacity 0.5s ease";
                alert.style.opacity = 0;
                setTimeout(() => alert.remove(), 500);
            }
        }, 5000);
    });
});

/**
 * Handles previewing images and client-side validations
 */
function setupImagePreview(inputId, previewId, placeholderId) {
    const fileInput = document.getElementById(inputId);
    const previewImg = document.getElementById(previewId);
    const placeholderDiv = document.getElementById(placeholderId);

    if (fileInput && previewImg && placeholderDiv) {
        fileInput.addEventListener("change", function () {
            const file = this.files[0];
            if (file) {
                // File extension check
                const filename = file.name.toLowerCase();
                const validExtensions = ['.jpg', '.jpeg', '.png', '.webp'];
                const isValidExtension = validExtensions.some(ext => filename.endsWith(ext));

                if (!isValidExtension) {
                    alert("Invalid file format. Only JPG, JPEG, PNG, and WEBP files are allowed.");
                    this.value = "";
                    previewImg.style.display = "none";
                    placeholderDiv.style.display = "block";
                    return;
                }

                // File size check (5MB)
                const maxSize = 5 * 1024 * 1024;
                if (file.size > maxSize) {
                    alert("File size exceeds 5MB limit. Please upload a smaller image.");
                    this.value = "";
                    previewImg.style.display = "none";
                    placeholderDiv.style.display = "block";
                    return;
                }

                // Read and preview
                const reader = new FileReader();
                reader.onload = function (e) {
                    previewImg.src = e.target.result;
                    previewImg.style.display = "block";
                    placeholderDiv.style.display = "none";
                };
                reader.readAsDataURL(file);
            } else {
                previewImg.style.display = "none";
                placeholderDiv.style.display = "block";
            }
        });
    }
}
