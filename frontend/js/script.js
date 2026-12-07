
// Smooth scrolling for navigation links
document.querySelectorAll('nav a, .hero-buttons a').forEach(link => {
    link.addEventListener('click', function(event) {
        const target = document.querySelector(this.getAttribute('href'));

        if (target) {
            event.preventDefault();
            target.scrollIntoView({
                behavior: 'smooth'
            });
        }
    });
});

// Display a welcome message in the browser console
console.log("MPLADS AI Website Loaded Successfully!");
