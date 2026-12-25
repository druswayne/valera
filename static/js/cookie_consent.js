(function () {
    var COOKIE_NAME = 'cookie_consent';
    var COOKIE_DAYS = 365;
    var ACCEPTED = 'accepted';
    var DECLINED = 'declined';

    function getCookie(name) {
        var escaped = name.replace(/([.$?*|{}()[\]\\/+^])/g, '\\$1');
        var match = document.cookie.match(new RegExp('(?:^|; )' + escaped + '=([^;]*)'));
        return match ? decodeURIComponent(match[1]) : '';
    }

    function setCookie(name, value, days) {
        var expires = '';
        if (days) {
            var date = new Date();
            date.setTime(date.getTime() + days * 24 * 60 * 60 * 1000);
            expires = '; expires=' + date.toUTCString();
        }
        document.cookie = name + '=' + encodeURIComponent(value) + expires + '; path=/; SameSite=Lax';
    }

    function hasChoice() {
        var value = getCookie(COOKIE_NAME);
        return value === ACCEPTED || value === DECLINED;
    }

    function hideBanner(banner) {
        banner.hidden = true;
    }

    function saveChoice(banner, value) {
        setCookie(COOKIE_NAME, value, COOKIE_DAYS);
        hideBanner(banner);
    }

    function initCookieConsent() {
        var banner = document.getElementById('cookieConsent');
        if (!banner) {
            return;
        }

        if (hasChoice()) {
            hideBanner(banner);
            return;
        }

        banner.hidden = false;

        var acceptBtn = document.getElementById('cookieConsentAccept');
        var declineBtn = document.getElementById('cookieConsentDecline');
        var moreBtn = document.getElementById('cookieConsentMore');
        var details = document.getElementById('cookieConsentDetails');

        if (acceptBtn) {
            acceptBtn.addEventListener('click', function () {
                saveChoice(banner, ACCEPTED);
            });
        }

        if (declineBtn) {
            declineBtn.addEventListener('click', function () {
                saveChoice(banner, DECLINED);
            });
        }

        if (moreBtn && details) {
            moreBtn.addEventListener('click', function () {
                var expanded = moreBtn.getAttribute('aria-expanded') === 'true';
                moreBtn.setAttribute('aria-expanded', expanded ? 'false' : 'true');
                details.hidden = expanded;
                moreBtn.textContent = expanded ? 'Подробнее' : 'Скрыть';
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initCookieConsent);
    } else {
        initCookieConsent();
    }
})();
