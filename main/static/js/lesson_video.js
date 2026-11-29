(function(){
    const iframe = document.getElementById('lesson-video');
    if(!iframe){
        return;
    }

    const seekTolerance = 1.25;
    let player = null;
    let furthestWatched = 0;
    let lastObservedTime = 0;
    let lastSampleAt = 0;
    let correctionUntil = 0;
    let pauseWhenReady = false;
    let completionSaved = false;
    let completionInProgress = false;
    let completionAttempted = false;

    function unlockLessonActivities(){
        document.querySelectorAll('[data-video-gated]').forEach(function(element){
            element.hidden = false;
            if(element.disabled){
                element.disabled = false;
                element.removeAttribute('aria-disabled');
            }
        });

        [
            'quiz-video-lock-note',
            'assignments-video-lock-note'
        ].forEach(function(id){
            const note = document.getElementById(id);
            if(note){
                note.hidden = true;
            }
        });
    }

    async function saveVideoCompletion(){
        if(completionSaved || completionInProgress || completionAttempted){
            return;
        }

        const form = document.getElementById('video-completion-form');
        if(!form){
            return;
        }

        const status = document.getElementById('video-watch-status');
        const csrfInput = form.querySelector('[name=csrfmiddlewaretoken]');
        if(!csrfInput || !form.dataset.completionUrl){
            console.error('Video completion form is unavailable.');
            return;
        }

        completionInProgress = true;
        completionAttempted = true;
        try{
            const response = await fetch(form.dataset.completionUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'X-CSRFToken': csrfInput.value,
                    'Accept': 'application/json'
                }
            });
            const result = await response.json();
            if(!response.ok || !result.success){
                throw new Error(result.error || 'Could not save video completion.');
            }

            completionSaved = true;
            unlockLessonActivities();
            if(status){
                status.textContent = 'Video tugadi. Endi test va vazifalardan foydalanishingiz mumkin.';
                status.classList.add('alert', 'alert-success');
            }
        }catch(error){
            console.error('Could not save video completion:', error);
            if(status){
                status.textContent = 'Video tugadi, lekin ruxsatni saqlab bo‘lmadi. Sahifani yangilab videoni qayta oxirigacha ko‘ring.';
                status.classList.add('alert', 'alert-danger');
            }
        }finally{
            completionInProgress = false;
        }
    }

    function pauseVideoWhenLeaving(){
        if(!player){
            pauseWhenReady = true;
            return;
        }

        const state = player.getPlayerState();
        if(
            state === YT.PlayerState.PLAYING
            || state === YT.PlayerState.BUFFERING
        ){
            player.pauseVideo();
        }
    }

    document.addEventListener('visibilitychange', function(){
        if(document.hidden){
            pauseVideoWhenLeaving();
        }
    });

    window.addEventListener('pagehide', pauseVideoWhenLeaving);

    function returnToWatchedPosition(){
        player.seekTo(furthestWatched, true);
        lastObservedTime = furthestWatched;
        lastSampleAt = performance.now();
        correctionUntil = lastSampleAt + 750;
    }

    function enforcePlaybackSpeed(){
        if(player.getPlaybackRate() !== 1){
            player.setPlaybackRate(1);
        }
    }

    function checkPlayback(){
        if(!player){
            return;
        }

        const now = performance.now();
        const currentTime = player.getCurrentTime();
        const state = player.getPlayerState();
        const elapsed = Math.max(0, (now - lastSampleAt) / 1000);

        enforcePlaybackSpeed();

        if(now < correctionUntil){
            lastObservedTime = Math.min(currentTime, furthestWatched);
            lastSampleAt = now;
            return;
        }

        if(state === YT.PlayerState.ENDED){
            const duration = player.getDuration();
            if(currentTime < duration - seekTolerance){
                returnToWatchedPosition();
            }else{
                furthestWatched = duration;
                lastObservedTime = currentTime;
                lastSampleAt = now;
                saveVideoCompletion();
            }
            return;
        }

        const allowedAdvance = elapsed + seekTolerance;
        const jumpedAhead =
            currentTime > furthestWatched + seekTolerance
            && currentTime - lastObservedTime > allowedAdvance;

        if(jumpedAhead){
            returnToWatchedPosition();
            return;
        }

        if(currentTime > furthestWatched){
            furthestWatched = currentTime;
        }
        lastObservedTime = currentTime;
        lastSampleAt = now;
    }

    function onPlayerReady(event){
        player = event.target;
        player.setPlaybackRate(1);

        if(player.getCurrentTime() > seekTolerance){
            player.seekTo(0, true);
        }

        if(pauseWhenReady || document.hidden){
            player.pauseVideo();
        }

        lastObservedTime = 0;
        lastSampleAt = performance.now();
        window.setInterval(checkPlayback, 250);
    }

    function onPlayerStateChange(event){
        if(!player){
            return;
        }

        const currentTime = player.getCurrentTime();
        if(event.data === YT.PlayerState.ENDED){
            checkPlayback();
            return;
        }

        if(currentTime > furthestWatched + seekTolerance){
            returnToWatchedPosition();
            return;
        }

        lastObservedTime = currentTime;
        lastSampleAt = performance.now();
    }

    function initializePlayer(){
        new YT.Player(iframe, {
            events: {
                onReady: onPlayerReady,
                onStateChange: onPlayerStateChange
            }
        });
    }

    window.onYouTubeIframeAPIReady = initializePlayer;

    if(window.YT && window.YT.Player){
        initializePlayer();
        return;
    }

    const apiScript = document.createElement('script');
    apiScript.src = 'https://www.youtube.com/iframe_api';
    apiScript.async = true;
    document.head.appendChild(apiScript);
})();
