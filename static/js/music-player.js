
// HALLYU RADIO

if (!window.hallyuMusicInitialized) {

    window.hallyuMusicInitialized = true;

    const audio = document.getElementById("globalAudio");
    const playButton = document.getElementById("playPause");
    const vinylPlayer = document.querySelector(".vinyl-player");

    // Page-specific playlists

    const playlists = {

        culture: [
            "/static/audio/culture/track1.mp3"
        ],

        hall_of_fame: [
            "/static/audio/hall_of_fame/track1.mp3"
        ],

        on_repeat: [
            "/static/audio/on_repeat/track1.mp3"
        ],

        seoul_bites: [
            "/static/audio/seoul_bites/track1.mp3"
        ],

        journal: [
            "/static/audio/journal/track1.mp3"
        ],

        explore_korea: [
            "/static/audio/explore_korea/track1.mp3"
        ]

    };

    let currentPlaylist = [];
    let currentTrack = 0;

    function getPageName() {

        const path = window.location.pathname;

        if (path.includes("culture")) return "culture";
        if (path.includes("hall-of-fame")) return "hall_of_fame";
        if (path.includes("on-repeat")) return "on_repeat";
        if (path.includes("seoul-bites")) return "seoul_bites";
        if (path.includes("journal")) return "journal";
        if (path.includes("explore-korea")) return "explore_korea";

        return "culture";
    }

    function loadTrack(index, shouldPlay = false) {

        if (currentPlaylist.length === 0) return;

        currentTrack =
            (index + currentPlaylist.length) % currentPlaylist.length;

        audio.src = currentPlaylist[currentTrack];

        if (shouldPlay) {
            audio.play().catch(() => {});
        }
    }

    function changePagePlaylist() {

        const wasPlaying = !audio.paused;
        const newPage = getPageName();
        const newPlaylist = playlists[newPage] || [];

        if (newPage === window.currentHallyuPage) return;

        window.currentHallyuPage = newPage;
        currentPlaylist = newPlaylist;
        currentTrack = 0;

        if (currentPlaylist.length > 0) {
            loadTrack(0, wasPlaying);
        }
    }

    playButton.addEventListener("click", function () {

    if (!audio.src && currentPlaylist.length > 0) {
        loadTrack(0);
    }

    if (audio.paused) {
        audio.play().catch(error => {
            console.log("Audio playback failed:", error);
        });
    } else {
        audio.pause();
    }

});

    audio.addEventListener("play", function () {
        vinylPlayer.classList.add("playing");
    });

    audio.addEventListener("pause", function () {
        vinylPlayer.classList.remove("playing");
    });

    audio.addEventListener("ended", function () {
        loadTrack(currentTrack + 1, true);
    });

    // Update playlist during Turbo navigation

    document.addEventListener("turbo:load", changePagePlaylist);

    // Initial page setup

    changePagePlaylist();

}
