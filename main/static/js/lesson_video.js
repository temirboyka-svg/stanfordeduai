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
