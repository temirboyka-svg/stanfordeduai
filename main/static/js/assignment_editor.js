(function(){
    const element = document.querySelector('[data-assignment-editor]');
    if(!element){
        return;
    }

    const status = document.querySelector('[data-assignment-editor-status]');
    const form = element.closest('form');
    const contentField = form && form.querySelector('[data-assignment-content]');
    const csrfInput = form && form.querySelector('[name=csrfmiddlewaretoken]');
    const uploadUrl = element.dataset.uploadUrl;

    function showError(message){
        if(status){
            status.textContent = message;
            status.hidden = false;
        }
    }

    if(!window.CKEDITOR || !form || !contentField || !csrfInput || !uploadUrl){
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
        SpecialCharactersEssentials,
        PasteFromOffice,
        Font,
        Alignment,
        Table,
        TableToolbar,
        Image,
        ImageCaption,
        ImageResize,
        ImageStyle,
        ImageToolbar,
        ImageInsert,
        ImageUpload
    } = window.CKEDITOR;
    if(!ClassicEditor || !SpecialCharacters || !SpecialCharactersEssentials ||
        !Image || !ImageInsert || !ImageUpload || !PasteFromOffice || !Table){
        showError('CKEditor muharriri to‘liq yuklanmadi. Sahifani yangilang.');
        return;
    }

    class AssignmentImageUploadAdapter{
        constructor(loader){
            this.loader = loader;
            this.xhr = null;
            this.pending = false;
        }

        upload(){
            return this.loader.file.then(file => new Promise((resolve, reject) => {
                const xhr = this.xhr = new XMLHttpRequest();
                const data = new FormData();
                data.append('upload', file, file.name);

                const lessonField = form.querySelector('[name=lesson]');
                const lessonId = form.dataset.lessonId ||
                    (lessonField && lessonField.value);
                if(lessonId){
                    data.append('lesson_id', lessonId);
                }

                const finish = () => {
                    if(this.pending){
                        window.assignmentImageUploadsPending -= 1;
                        this.pending = false;
                    }
                };

                this.pending = true;
                window.assignmentImageUploadsPending += 1;
                xhr.open('POST', uploadUrl, true);
                xhr.responseType = 'json';
                xhr.setRequestHeader('X-CSRFToken', csrfInput.value);
                xhr.addEventListener('load', () => {
                    finish();
                    const response = xhr.response;
                    if(xhr.status < 200 || xhr.status >= 300 ||
                        !response || !response.url){
                        const message = response && response.error &&
                            response.error.message;
                        reject(new Error(message || 'Rasmni yuklab bo‘lmadi.'));
                        return;
                    }
                    resolve({default: response.url});
                });
                xhr.addEventListener('error', () => {
                    finish();
                    reject(new Error('Rasmni yuklashda tarmoq xatosi yuz berdi.'));
                });
                xhr.addEventListener('abort', () => {
                    finish();
                    reject(new Error('Rasm yuklash bekor qilindi.'));
                });
                xhr.upload.addEventListener('progress', event => {
                    if(event.lengthComputable){
                        this.loader.uploadTotal = event.total;
                        this.loader.uploaded = event.loaded;
                    }
                });
                xhr.send(data);
            }));
        }

        abort(){
            if(this.xhr){
                this.xhr.abort();
            }
        }
    }

    function AssignmentImageUploadPlugin(editor){
        editor.plugins.get('FileRepository').createUploadAdapter =
            loader => new AssignmentImageUploadAdapter(loader);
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
                const text = node.textContent.trim();
                return text || (node.querySelector('img') ? '[Rasm]' : '');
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
    window.assignmentImageUploadsPending = 0;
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
            PasteFromOffice,
            Font,
            Alignment,
            Table,
            TableToolbar,
            Image,
            ImageCaption,
            ImageResize,
            ImageStyle,
            ImageToolbar,
            ImageInsert,
            ImageUpload,
            AssignmentImageUploadPlugin,
            ProgrammingSpecialCharacters
        ],
        toolbar: [
            'undo', 'redo', '|',
            'heading', '|',
            'bold', 'italic', 'underline', 'strikethrough', '|',
            'fontFamily', 'fontSize', 'fontColor', 'fontBackgroundColor', '|',
            'bulletedList', 'numberedList', 'blockQuote', '|',
            'alignment', 'link', 'code', 'codeBlock', '|',
            'insertTable', 'insertImage', 'specialCharacters'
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
        image: {
            upload: {
                types: ['jpeg', 'png', 'gif', 'bmp', 'webp']
            },
            toolbar: [
                'toggleImageCaption',
                'imageTextAlternative',
                '|',
                'imageStyle:inline',
                'imageStyle:block',
                'imageStyle:side',
                '|',
                'resizeImage'
            ]
        },
        table: {
            contentToolbar: [
                'tableColumn',
                'tableRow',
                'mergeTableCells'
            ]
        },
        root: {
            placeholder: 'Birinchi sarlavha/paragraf — vazifa nomi. Keyingi qism — vazifa sharti.'
        }
    }).then(function(editor){
        window.assignmentEditor = editor;
        editor.model.document.on('change:data', function(){
            contentField.value = editor.getData();
            if(status){
                status.textContent = '';
                status.hidden = true;
            }
        });
        form.addEventListener('submit', function(event){
            contentField.value = editor.getData();
            if(window.assignmentImageUploadsPending > 0){
                event.preventDefault();
                showError('Rasm yuklanmoqda. Tugagach, saqlashni qayta bosing.');
                return;
            }
            const parts = getParts(editor);
            if(!parts.title || !parts.description){
                event.preventDefault();
                showError('Vazifa nomi va shartini to‘ldiring.');
                editor.editing.view.focus();
            }
        });
        if(!editor.getData().trim()){
            editor.editing.view.focus();
        }
        return editor;
    }).catch(function(error){
        console.error('CKEditor could not be initialized.', error);
        showError('CKEditor ishga tushmadi. Sahifani yangilab qayta urinib ko‘ring.');
        return null;
    });
})();
