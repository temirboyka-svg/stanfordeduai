(function(){
    let pasteWarningTimer;
    let blurReportTimer;
    let compilerTabHasBeenFocused = false;
    const compilerActivityStorageKey = 'stanford-compiler-tab-active';
    const compilerSessionToken = new URLSearchParams(
        window.location.search
    ).get('compiler_session');
    const compilerFocusStorageKey = compilerSessionToken
        ? 'stanford-compiler-focus:' + compilerSessionToken
        : null;

    function reportFocus(focused){
        const hasFocus = Boolean(
            focused
            && document.hasFocus()
            && !document.hidden
        );

        if(hasFocus){
            compilerTabHasBeenFocused = true;
        }

        if(compilerTabHasBeenFocused){
            const focusValue = hasFocus ? '1' : '0';
            window.localStorage.setItem(
                compilerActivityStorageKey,
                focusValue
            );
            if(compilerFocusStorageKey){
                window.localStorage.setItem(
                    compilerFocusStorageKey,
                    focusValue
                );
            }
        }
    }

    function isLocalCompilerEditor(target){
        const isAceTextInput =
            target
            && target.classList
            && target.classList.contains('ace_text-input')
            && document.getElementById('editor');

        return Boolean(
            isAceTextInput
            || (
                target
                && typeof target.closest === 'function'
                && target.closest(
                    '#editor, #htmlCode, #cssCode, #jsCode, #stdin'
                )
            )
        );
    }

    function showPasteWarning(){
        let warning = document.getElementById('compiler-paste-warning');
        if(!warning){
            warning = document.createElement('div');
            warning.id = 'compiler-paste-warning';
            warning.setAttribute('role', 'status');
            warning.setAttribute('aria-live', 'polite');
            warning.textContent =
                "Compilerda copy-paste o'chirilgan. Kodni o'zingiz yozing.";
            warning.style.position = 'fixed';
            warning.style.left = '50%';
            warning.style.bottom = '20px';
            warning.style.transform = 'translateX(-50%)';
            warning.style.zIndex = '99999';
            warning.style.padding = '12px 18px';
            warning.style.borderRadius = '8px';
            warning.style.background = '#fef3c7';
            warning.style.color = '#713f12';
            warning.style.boxShadow = '0 4px 14px rgba(0,0,0,.2)';
            document.body.appendChild(warning);
        }

        warning.style.display = 'block';
        window.clearTimeout(pasteWarningTimer);
        pasteWarningTimer = window.setTimeout(function(){
            warning.style.display = 'none';
        }, 3000);
    }

    function blockPaste(event){
        if(!isLocalCompilerEditor(event.target)){
            return;
        }

        event.preventDefault();
        showPasteWarning();
    }

    document.addEventListener('paste', blockPaste, true);
    document.addEventListener('drop', blockPaste, true);
    document.addEventListener('beforeinput', function(event){
        if(
            event.inputType === 'insertFromPaste'
            || event.inputType === 'insertFromDrop'
        ){
            blockPaste(event);
        }
    }, true);
    document.addEventListener('keydown', function(event){
        if(!isLocalCompilerEditor(event.target)){
            return;
        }

        const isPasteShortcut =
            (event.ctrlKey || event.metaKey)
            && event.key.toLowerCase() === 'v';
        const isShiftInsert = event.shiftKey && event.key === 'Insert';

        if(isPasteShortcut || isShiftInsert){
            blockPaste(event);
        }
    }, true);

    window.addEventListener(
        'stanford-compiler-paste-attempt',
        showPasteWarning
    );

    window.addEventListener('focus', function(){
        window.clearTimeout(blurReportTimer);
        reportFocus(true);
    });

    window.addEventListener('blur', function(){
        window.clearTimeout(blurReportTimer);
        blurReportTimer = window.setTimeout(function(){
            reportFocus(document.hasFocus());
        }, 200);
    });

    window.addEventListener('beforeunload', function(){
        reportFocus(false);
    });

    document.addEventListener('visibilitychange', function(){
        reportFocus(document.hasFocus());
    });

    reportFocus(document.hasFocus());
})();
