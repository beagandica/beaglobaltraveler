/* Shared "Get directions" links for city guide cards and map popups.
 *
 * Load this after leaflet.js and map.js, before the guide's own script.
 * It reads the guide's foodData and landmarkData arrays and builds
 * Google Maps directions URLs. No API key, no geolocation request.
 *
 * A recommendation gets a link only when it points to one clear place:
 * - it has valid lat/lng (preferred) or an address field,
 * - its area (hood) does not say it is in many places or on a route,
 * - its name does not say it is a moving tour, cruise or day trip,
 * - the guide did not set directions: false on the item,
 * - no other food or landmark item that passes the rules above uses the exact same pin.
 */
var TravelDirections = (function() {
    var BASE_URL = 'https://www.google.com/maps/dir/?api=1';
    var MANY_PLACES = /\b(multiple|various)\b|\/|\sto\s/i;
    var NOT_ONE_PLACE = /\b(day trip|tour|cruise|island hopping)\b/i;

    function isCoordinate(value, limit) {
        return typeof value === 'number' && isFinite(value) && Math.abs(value) <= limit;
    }

    /* Items that the guide itself says are not one clear place. */
    function isExcluded(item) {
        return !item || item.directions === false ||
            MANY_PLACES.test(item.hood || '') || NOT_ONE_PLACE.test(item.name || '');
    }

    /* Two different linkable places on one pin means at least one pin is a placeholder.
     * Items already excluded for another reason do not count. */
    function sharesPin(item, items) {
        if (!isCoordinate(item.lat, 90) || !isCoordinate(item.lng, 180)) return false;
        for (var i = 0; i < (items || []).length; i++) {
            var other = items[i];
            if (other && other !== item && !isExcluded(other) &&
                    other.lat === item.lat && other.lng === item.lng &&
                    plainText(other.name) !== plainText(item.name)) {
                return true;
            }
        }
        return false;
    }

    function destinationFor(item, items) {
        if (isExcluded(item) || sharesPin(item, items)) return null;
        if (isCoordinate(item.lat, 90) && isCoordinate(item.lng, 180) && (item.lat !== 0 || item.lng !== 0)) {
            return item.lat + ',' + item.lng;
        }
        if (typeof item.address === 'string' && item.address.trim()) return item.address.trim();
        return null;
    }

    function directionsUrl(item, items) {
        var destination = destinationFor(item, items);
        if (!destination) return null;
        return BASE_URL + '&destination=' + encodeURIComponent(destination);
    }

    function plainText(html) {
        var doc = new DOMParser().parseFromString(String(html || ''), 'text/html');
        return doc.body.textContent.replace(/\s+/g, ' ').trim();
    }

    function createLink(item, items) {
        var url = directionsUrl(item, items);
        if (!url) return null;
        var name = plainText(item.name);
        var link = document.createElement('a');
        link.className = 'directions-link';
        link.href = url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.setAttribute('aria-label', 'Get directions to ' + name);
        link.title = 'Opens Google Maps in a new tab';
        link.textContent = 'Get directions';
        return link;
    }

    function guideItems() {
        var items = [];
        /* Guides declare these with top-level const, so they are not on window. */
        if (typeof foodData !== 'undefined' && foodData) items = items.concat(foodData);
        if (typeof landmarkData !== 'undefined' && landmarkData) items = items.concat(landmarkData);
        return items;
    }

    function findByName(items, name) {
        for (var i = 0; i < items.length; i++) {
            if (plainText(items[i].name) === name) return items[i];
        }
        return null;
    }

    function addToCards(container, items) {
        var cards = container.querySelectorAll('.card');
        for (var i = 0; i < cards.length; i++) {
            var nameEl = cards[i].querySelector('.card-name');
            if (!nameEl || cards[i].querySelector('.directions-link')) continue;
            var link = createLink(findByName(items, plainText(nameEl.textContent)), items);
            if (link) cards[i].appendChild(link);
        }
    }

    function watchCards(id, items) {
        var container = document.getElementById(id);
        if (!container) return;
        addToCards(container, items);
        /* Some guides re-render cards when a filter changes. */
        new MutationObserver(function() {
            addToCards(container, items);
        }).observe(container, {childList: true});
    }

    /* The popup heading is the first element with its own text, e.g. "<b>🍜 Name</b>". */
    function popupHeading(html) {
        var doc = new DOMParser().parseFromString(html, 'text/html');
        var elements = doc.body.getElementsByTagName('*');
        for (var i = 0; i < elements.length; i++) {
            var nodes = elements[i].childNodes;
            for (var j = 0; j < nodes.length; j++) {
                if (nodes[j].nodeType === 3 && nodes[j].nodeValue.trim()) {
                    return plainText(elements[i].textContent);
                }
            }
        }
        return '';
    }

    function itemForPopup(popup, items) {
        var source = popup._source;
        var content = popup.getContent();
        if (!source || !source.getLatLng || typeof content !== 'string') return null;
        var position = source.getLatLng();
        var heading = popupHeading(content);
        for (var i = 0; i < items.length; i++) {
            var item = items[i];
            var title = plainText((item.emoji || '') + ' ' + item.name);
            if (item.lat === position.lat && item.lng === position.lng &&
                    (heading === title || heading === plainText(item.name))) {
                return item;
            }
        }
        return null;
    }

    function addToPopup(event) {
        var popup = event.popup;
        if (!popup || popup._directionsChecked) return;
        popup._directionsChecked = true;
        var items = guideItems();
        var link = createLink(itemForPopup(popup, items), items);
        if (!link) return;
        var wrapper = document.createElement('div');
        wrapper.className = 'directions-popup';
        wrapper.appendChild(link);
        popup.setContent(popup.getContent() + wrapper.outerHTML);
    }

    if (typeof L !== 'undefined' && L.Map) {
        L.Map.addInitHook(function() {
            this.on('popupopen', addToPopup);
        });
    }

    document.addEventListener('DOMContentLoaded', function() {
        var items = guideItems();
        if (!items.length) return;
        watchCards('food-cards', items);
        watchCards('landmark-cards', items);
    });

    return {
        destinationFor: destinationFor,
        directionsUrl: directionsUrl,
        createLink: createLink
    };
})();
