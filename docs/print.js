/* Print or save (as PDF) only the day-by-day itinerary of a city guide. */
(function() {
    var MODE_CLASS = 'print-itinerary-mode';

    function findItinerarySection() {
        var timeline = document.getElementById('timeline');
        if (!timeline) return null;
        return timeline.closest('.section') || timeline.parentElement;
    }

    // Mark the section and its ancestors so print.css can hide everything else.
    function markPrintPath(section) {
        var node = section.parentElement;
        section.classList.add('print-itinerary-target');
        while (node && node !== document.documentElement) {
            node.classList.add('print-itinerary-path');
            node = node.parentElement;
        }
    }

    function buildHeader(section) {
        var header = document.createElement('div');
        var title = document.createElement('p');
        var source = document.createElement('p');
        header.className = 'print-itinerary-header';
        title.className = 'print-itinerary-title';
        source.className = 'print-itinerary-source';
        header.appendChild(title);
        header.appendChild(source);
        section.insertBefore(header, section.firstChild);
        return header;
    }

    function fillHeader(header) {
        var heading = document.querySelector('.hero h1') || document.querySelector('h1');
        var link = document.createElement('a');
        var source = header.querySelector('.print-itinerary-source');
        header.querySelector('.print-itinerary-title').textContent =
            heading ? heading.textContent.trim() : document.title;
        link.href = window.location.href;
        link.textContent = window.location.href;
        source.textContent = 'Source: ';
        source.appendChild(link);
    }

    function init() {
        var buttons = document.querySelectorAll('[data-print-itinerary]');
        var section = findItinerarySection();
        var header;
        var i;
        if (!section || !buttons.length) return;
        markPrintPath(section);
        header = buildHeader(section);
        window.addEventListener('afterprint', function() {
            document.documentElement.classList.remove(MODE_CLASS);
        });
        for (i = 0; i < buttons.length; i++) {
            buttons[i].addEventListener('click', function() {
                fillHeader(header);
                document.documentElement.classList.add(MODE_CLASS);
                window.print();
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
