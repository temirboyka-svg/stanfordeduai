(function(){
    if(!window.pdfjsLib){
        document.querySelectorAll('[data-guide-reader]').forEach(function(reader){
            reader.querySelector('.guide-page-count').textContent =
                'PDF o‘quvchisi yuklanmadi';
            reader.querySelector('.guide-reader-status').textContent =
                'PDF o‘quvchisini yuklab bo‘lmadi. Internet aloqasini tekshiring.';
        });
        return;
    }

    window.pdfjsLib.GlobalWorkerOptions.workerSrc =
        'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';

    function unlockActivities(){
        document.querySelectorAll('[data-guide-gated]').forEach(function(element){
            element.hidden = false;
            if(element.disabled){
                element.disabled = false;
                element.removeAttribute('aria-disabled');
            }
        });

        ['quiz-guide-lock-note', 'assignments-guide-lock-note'].forEach(function(id){
            const note = document.getElementById(id);
            if(note){
                note.hidden = true;
            }
        });
    }

    async function initializeReader(reader){
        const canvas = reader.querySelector('.guide-page');
        const context = canvas.getContext('2d');
        const pageCount = reader.querySelector('.guide-page-count');
        const status = reader.querySelector('.guide-reader-status');
        const previousButton = reader.querySelector('[data-page-previous]');
        const nextButton = reader.querySelector('[data-page-next]');
        const pageWrap = reader.querySelector('.guide-page-wrap');
        const trackProgress = reader.dataset.trackProgress === 'true';
        let pdf;
        let currentPage = 1;
        let isRendering = false;
        let savedPage = 0;

        async function saveProgress(pageNumber){
            if(!trackProgress || reader.dataset.completed === 'true'){
                return;
            }

            const csrfInput = document.querySelector(
                'input[name="csrfmiddlewaretoken"]'
            );
            if(!csrfInput){
                throw new Error('Xavfsizlik tokeni topilmadi.');
            }

            const response = await fetch(reader.dataset.progressUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'X-CSRFToken': csrfInput.value,
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'Accept': 'application/json'
                },
                body: new URLSearchParams({
                    material_id: reader.dataset.materialId,
                    page_number: String(pageNumber),
                    page_count: String(pdf.numPages)
                })
            });
            const result = await response.json();
            if(!response.ok || !result.success){
                throw new Error(result.error || 'O‘qish holatini saqlab bo‘lmadi.');
            }

            savedPage = result.furthest_page;
            if(result.completed){
                reader.dataset.completed = 'true';
                status.textContent = 'Kitob oxirigacha o‘qildi.';
                const badge = document.createElement('p');
                badge.className = 'guide-completed-badge';
                badge.textContent = '✅ Qo‘llanma o‘qib bo‘lingan';
                if(!reader.querySelector('.guide-completed-badge')){
                    reader.insertBefore(badge, reader.querySelector('.guide-download'));
                }

                if(result.all_guides_completed){
                    unlockActivities();
                    const lockStatus = document.getElementById('guide-lock-status');
                    if(lockStatus){
                        lockStatus.textContent =
                            'Barcha qo‘llanmalar o‘qildi. Test va vazifalar ochildi.';
                        lockStatus.classList.add('guide-unlocked-status');
                    }
                }
            }else{
                status.textContent = 'O‘qish jarayoni saqlandi.';
            }
        }

        async function renderPage(pageNumber, save){
            if(isRendering){
                return;
            }
            isRendering = true;
            previousButton.disabled = true;
            nextButton.disabled = true;
            try{
                const page = await pdf.getPage(pageNumber);
                const baseViewport = page.getViewport({scale: 1});
                const maxWidth = Math.max(240, pageWrap.clientWidth - 28);
                const maxHeight = Math.max(300, window.innerHeight * 0.62);
                const scale = Math.min(
                    maxWidth / baseViewport.width,
                    maxHeight / baseViewport.height,
                    1.5
                );
                const viewport = page.getViewport({scale: scale});
                const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);

                canvas.width = Math.floor(viewport.width * pixelRatio);
                canvas.height = Math.floor(viewport.height * pixelRatio);
                canvas.style.width = Math.floor(viewport.width) + 'px';
                canvas.style.height = Math.floor(viewport.height) + 'px';
                await page.render({
                    canvasContext: context,
                    viewport: viewport,
                    transform: pixelRatio === 1
                        ? null
                        : [pixelRatio, 0, 0, pixelRatio, 0, 0]
                }).promise;

                currentPage = pageNumber;
                pageCount.textContent =
                    'Sahifa ' + currentPage + ' / ' + pdf.numPages;
                if(save){
                    await saveProgress(currentPage);
                }
                previousButton.disabled = currentPage <= 1;
                nextButton.disabled =
                    currentPage >= pdf.numPages
                    || (trackProgress && savedPage < currentPage);
            }catch(error){
                console.error('Could not render lesson guide page:', error);
                status.textContent =
                    'Sahifa yoki o‘qish holatini saqlashda xatolik: '
                    + (error.message || 'qayta urinib ko‘ring.')
                    + ' Sahifani yangilab qayta urinib ko‘ring.';
                nextButton.disabled = true;
            }finally{
                isRendering = false;
            }
        }

        function turnPage(direction){
            const targetPage = currentPage + direction;
            if(
                isRendering
                || targetPage < 1
                || targetPage > pdf.numPages
            ){
                return;
            }

            reader.classList.toggle(
                'guide-turning-forward',
                direction > 0
            );
            reader.classList.toggle(
                'guide-turning-back',
                direction < 0
            );
            renderPage(targetPage, direction > 0).finally(function(){
                reader.classList.remove(
                    'guide-turning-forward',
                    'guide-turning-back'
                );
            });
        }

        try{
            pdf = await window.pdfjsLib.getDocument(reader.dataset.pdfUrl).promise;
            const startPage = Number.parseInt(reader.dataset.startPage, 10);
            const recordedPageCount = Number.parseInt(
                reader.dataset.recordedPageCount,
                10
            );
            const sameDocument = recordedPageCount === pdf.numPages;
            currentPage = sameDocument && Number.isFinite(startPage)
                ? Math.max(1, Math.min(startPage, pdf.numPages))
                : 1;
            savedPage = sameDocument ? Math.max(0, currentPage - 1) : 0;
            if(reader.dataset.completed === 'true'){
                savedPage = pdf.numPages;
            }

            previousButton.addEventListener('click', function(){
                turnPage(-1);
            });
            nextButton.addEventListener('click', function(){
                turnPage(1);
            });
            let touchStartX = null;
            pageWrap.addEventListener('touchstart', function(event){
                if(event.touches.length === 1){
                    touchStartX = event.touches[0].clientX;
                }
            }, {passive: true});
            pageWrap.addEventListener('touchend', function(event){
                if(touchStartX === null || event.changedTouches.length !== 1){
                    return;
                }
                const delta = event.changedTouches[0].clientX - touchStartX;
                touchStartX = null;
                if(Math.abs(delta) > 55){
                    turnPage(delta < 0 ? 1 : -1);
                }
            }, {passive: true});
            window.addEventListener('resize', function(){
                if(!isRendering){
                    renderPage(currentPage, false);
                }
            });

            if(trackProgress && reader.dataset.completed !== 'true'){
                savedPage = Math.max(0, currentPage - 1);
            }
            await renderPage(currentPage, trackProgress);
        }catch(error){
            console.error('Could not load lesson guide:', error);
            pageCount.textContent = 'PDF yuklanmadi';
            status.textContent =
                'PDF faylni ochib bo‘lmadi. Fayl buzilmaganini va internet aloqasini tekshiring.';
        }
    }

    document.querySelectorAll('[data-guide-reader]').forEach(initializeReader);
})();
