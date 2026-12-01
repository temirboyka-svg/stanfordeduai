(function(){
    const element = document.querySelector('[data-assignment-editor]');
    if(!element){
        return;
    }

    const status = document.querySelector('[data-assignment-editor-status]');
    const form = element.closest('form');
    const contentField = form && form.querySelector('[data-assignment-content]');

    function showError(message){
        if(status){
            status.textContent = message;
            status.hidden = false;
        }
    }

    if(!window.CKEDITOR || !form || !contentField){
        showError('CKEditor yuklanmadi. Sahifani yangilab qayta urinib ko‘ring.');
        return;
    }

    const {
        ClassicEditor,
        Essentials,
        Paragraph,
        Heading,
        Bold,
        Italic,
        Underline,
        Strikethrough,
        Link,
        List,
        BlockQuote,
        Code,
        CodeBlock,
        SpecialCharacters,
        SpecialCharactersEssentials
    } = window.CKEDITOR;
    if(!ClassicEditor || !SpecialCharacters || !SpecialCharactersEssentials){
        showError('CKEditor muharriri to‘liq yuklanmadi. Sahifani yangilang.');
        return;
    }

    function ProgrammingSpecialCharacters(editor){
        editor.plugins.get('SpecialCharacters').addItems('Programming', [
            {title: 'Programming: @', character: '@'},
            {title: 'Programming: #', character: '#'},
            {title: 'Programming: $', character: '$'},
            {title: 'Programming: %', character: '%'},
            {title: 'Programming: &', character: '&'},
            {title: 'Programming: *', character: '*'},
            {title: 'Programming: plus', character: '+'},
            {title: 'Programming: minus', character: '-'},
            {title: 'Programming: equals', character: '='},
            {title: 'Programming: slash', character: '/'},
            {title: 'Programming: question mark', character: '?'},
            {title: 'Programming: exclamation mark', character: '!'},
            {title: 'Programming: caret', character: '^'},
            {title: 'Programming: underscore', character: '_'},
            {title: 'Programming: semicolon', character: ';'},
            {title: 'Programming: colon', character: ':'},
            {title: 'Programming: apostrophe', character: "'"},
            {title: 'Programming: quotation mark', character: '"'},
            {title: 'Programming: backslash', character: '\\'},
            {title: 'Programming: pipe', character: '|'},
            {title: 'Programming: tilde', character: '~'},
            {title: 'Programming: backtick', character: '`'},
            {title: 'Programming: less than', character: '<'},
            {title: 'Programming: greater than', character: '>'},
            {title: 'Programming: braces', character: '{}'},
            {title: 'Programming: brackets', character: '[]'},
            {title: 'Programming: parentheses', character: '()'},
            {title: 'Programming: arrow', character: '=>'},
            {title: 'Programming: strict equality', character: '==='},
            {title: 'Programming: inequality', character: '!='}
        ], {label: 'Dasturlash'});
    }

    function getParts(editor){
        const container = document.createElement('div');
        container.innerHTML = editor.getData();
        const titleNode = container.querySelector('h1,h2,h3,h4,h5,h6') ||
            container.querySelector('p');
        const title = titleNode ? titleNode.textContent.trim() : '';
        if(titleNode){
            titleNode.remove();
        }
        const description = Array.from(container.children)
            .map(function(node){
                return node.textContent.trim();
            })
            .filter(Boolean)
            .join('\n');
        return {title: title, description: description};
    }

    function escapeHTML(value){
        return String(value)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function setContent(title, description){
        const paragraphs = String(description || '')
            .split(/\n+/)
            .map(function(line){
                return line.trim();
            })
            .filter(Boolean)
            .map(function(line){
                return '<p>' + escapeHTML(line) + '</p>';
            });
        window.assignmentEditor.setData(
            '<h2>' + escapeHTML(title || '') + '</h2>' + paragraphs.join('')
        );
    }

    window.getAssignmentEditorParts = function(){
        return getParts(window.assignmentEditor);
    };
    window.setAssignmentEditorContent = setContent;
    window.assignmentEditor = null;
    window.assignmentEditorReady = ClassicEditor.create({
        attachTo: element,
        licenseKey: 'GPL',
        plugins: [
            Essentials,
            Paragraph,
            Heading,
            Bold,
            Italic,
            Underline,
            Strikethrough,
            Link,
            List,
            BlockQuote,
            Code,
            CodeBlock,
            SpecialCharacters,
            SpecialCharactersEssentials,
            ProgrammingSpecialCharacters
        ],
        toolbar: [
            'undo', 'redo', '|',
            'heading', '|',
            'bold', 'italic', 'underline', 'strikethrough', '|',
            'bulletedList', 'numberedList', 'blockQuote', '|',
            'link', 'code', 'codeBlock', 'specialCharacters'
        ],
        heading: {
            options: [
                {model: 'paragraph', title: 'Oddiy matn', class: 'ck-heading_paragraph'},
                {model: 'heading2', view: 'h2', title: 'Vazifa nomi', class: 'ck-heading_heading2'},
                {model: 'heading3', view: 'h3', title: 'Sarlavha', class: 'ck-heading_heading3'}
            ]
        },
        codeBlock: {
            languages: [
                {language: 'plaintext', label: 'Oddiy matn'},
                {language: 'python', label: 'Python'},
                {language: 'javascript', label: 'JavaScript'},
                {language: 'typescript', label: 'TypeScript'},
                {language: 'html', label: 'HTML'},
                {language: 'css', label: 'CSS'},
                {language: 'json', label: 'JSON'},
                {language: 'java', label: 'Java'},
                {language: 'cpp', label: 'C++'},
                {language: 'c', label: 'C'},
                {language: 'sql', label: 'SQL'}
            ]
        },
        root: {
            placeholder: 'Birinchi sarlavha/paragraf — vazifa nomi. Keyingi qism — vazifa sharti.'
        }
    }).then(function(editor){
        window.assignmentEditor = editor;
        form.addEventListener('submit', function(event){
            contentField.value = editor.getData();
            const parts = getParts(editor);
            if(!parts.title || !parts.description){
                event.preventDefault();
                showError('Vazifa nomi va shartini to‘ldiring.');
                editor.editing.view.focus();
            }
        });
        return editor;
    }).catch(function(error){
        console.error('CKEditor could not be initialized.', error);
        showError('CKEditor ishga tushmadi. Sahifani yangilab qayta urinib ko‘ring.');
        return null;
    });
})();
