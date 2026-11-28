(function(){
    function reportFocus(focused){
        if(!window.opener || window.opener.closed){
            return;
        }

        const openerFocused = !focused
            && window.opener.document.hasFocus();

        window.opener.postMessage(
            {
                type: 'stanford-compiler-focus',
                focused: focused,
                openerFocused: openerFocused
            },
            window.location.origin
        );
    }

    window.addEventListener('focus', function(){
        reportFocus(true);
    });

    window.addEventListener('blur', function(){
        reportFocus(false);
    });

    window.addEventListener('beforeunload', function(){
        reportFocus(false);
    });

    reportFocus(document.hasFocus());
})();
