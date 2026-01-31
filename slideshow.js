const slides = Array.from(document.querySelectorAll('.slide'));
let index = 0;
const counter = document.getElementById('counter');

function show(i){
  slides.forEach(s=>s.classList.remove('active'));
  index = (i + slides.length) % slides.length;
  slides[index].classList.add('active');
  counter.textContent = `${index+1} / ${slides.length}`;
}

function next(){ show(index+1); }
function prev(){ show(index-1); }

window.addEventListener('keydown', (e)=>{
  if(e.key === 'ArrowRight' || e.key === 'PageDown' || e.key === ' '){ next(); }
  if(e.key === 'ArrowLeft' || e.key === 'PageUp'){ prev(); }
});

let startX = null;
window.addEventListener('touchstart', e=>{ startX = e.touches[0].clientX; });
window.addEventListener('touchend', e=>{
  if(startX===null) return;
  const dx = e.changedTouches[0].clientX - startX;
  if(Math.abs(dx) > 40){ dx < 0 ? next() : prev(); }
  startX=null;
});

show(0);

async function exportPPTX(){
    try {
        const btn = document.querySelector('button[onclick="exportPPTX()"]');
        if (btn) btn.textContent = 'Exportando...';
        
        const pptx = new PptxGenJS();
        pptx.layout = 'LAYOUT_WIDE';
        pptx.title = 'LAMINAR - Slideshow';
        pptx.author = 'Manuel Palenque';

        const SLIDE_W = 13.333;
        const SLIDE_H = 7.5;
        const PADDING_X = 0.5;
        const PADDING_Y = 0.4;

        const PINE = '0A211F';
        const CLOUD = 'F7F9F2';
        const SPARK = 'D8FF85';
        
        const TITLE_FONT = 'Open Sans';
        const BODY_FONT = 'Open Sans';
        const SUBTITLE_FONT = 'Lora';

        const FONT_SIZES = {
            hero: { title: 48, subtitle: 24, body: 18 },
            standard: { title: 40, subtitle: 22, body: 16 },
            dense: { title: 32, subtitle: 20, body: 13 }
        };

        for (const slide of slides) {
            const s = pptx.addSlide();
            s.background = { color: PINE };

            const isHero = slide.classList.contains('layout-hero');
            const isDense = slide.classList.contains('layout-dense');
            const layout = isHero ? 'hero' : (isDense ? 'dense' : 'standard');
            const sizes = FONT_SIZES[layout];

            const hasMedia = slide.classList.contains('has-media');
            const isTextHeavy = slide.classList.contains('text-heavy');
            const isTitleOnly = slide.classList.contains('title-only');
            const isSlide1 = slide.dataset.index === '1';

            let contentX = PADDING_X;
            let contentY = PADDING_Y;
            let contentW, mediaX, mediaW, mediaH;

            if (hasMedia) {
                if (isTextHeavy) {
                    contentW = (SLIDE_W - PADDING_X * 2) * 0.62;
                    mediaW = (SLIDE_W - PADDING_X * 2) * 0.35;
                    mediaX = contentX + contentW + 0.3;
                } else {
                    contentW = (SLIDE_W - PADDING_X * 2) * 0.48;
                    mediaW = (SLIDE_W - PADDING_X * 2) * 0.48;
                    mediaX = SLIDE_W / 2 + 0.15;
                }
                mediaH = SLIDE_H - PADDING_Y * 2;
            } else {
                contentW = SLIDE_W - PADDING_X * 2;
            }

            if (isSlide1) {
                contentX = 0.8;
                contentW = SLIDE_W * 0.42;
                mediaX = SLIDE_W * 0.5;
                mediaW = SLIDE_W * 0.5;
                mediaH = SLIDE_H;
            }

            // Get title
            const titleEl = slide.querySelector('h1');
            const title = titleEl?.innerText || '';
            
            // Get subtitle - check both inside and outside body
            let subtitleEl = slide.querySelector('.content > .subtitle');
            if (!subtitleEl) {
                subtitleEl = slide.querySelector('.body > .subtitle');
            }
            if (!subtitleEl) {
                subtitleEl = slide.querySelector('.body p.subtitle');
            }
            const subtitle = subtitleEl?.innerText || '';

            // Get body text - exclude subtitle
            const bodyEl = slide.querySelector('.body');
            let bodyText = '';
            if (bodyEl && !isTitleOnly) {
                const clone = bodyEl.cloneNode(true);
                const subtitleInBody = clone.querySelector('.subtitle');
                if (subtitleInBody) subtitleInBody.remove();
                bodyText = clone.innerText?.trim() || '';
            }

            let currentY = contentY;

            if (title) {
                const titleH = isHero ? 1.5 : (isDense ? 0.9 : 1.2);
                s.addText(title, {
                    x: contentX, y: currentY, w: contentW, h: titleH,
                    fontSize: sizes.title, color: CLOUD, fontFace: TITLE_FONT,
                    bold: false, valign: 'top'
                });
                currentY += titleH;
            }

            if (subtitle) {
                s.addText(subtitle, {
                    x: contentX, y: currentY, w: contentW, h: 0.5,
                    fontSize: sizes.subtitle, color: SPARK, fontFace: SUBTITLE_FONT,
                    italic: true, valign: 'top'
                });
                currentY += 0.55;
            }

            if (bodyText) {
                const bodyH = SLIDE_H - currentY - PADDING_Y - 0.1;
                s.addText(bodyText, {
                    x: contentX, y: currentY + 0.1, w: contentW, h: bodyH,
                    fontSize: sizes.body, color: CLOUD, fontFace: BODY_FONT,
                    valign: 'top', lineSpacingMultiple: 1.35
                });
            }

            // Add image
            const img = slide.querySelector('.media-img');
            if (img && img.src && hasMedia) {
                try {
                    const response = await fetch(img.src);
                    const blob = await response.blob();
                    const base64 = await new Promise((resolve) => {
                        const reader = new FileReader();
                        reader.onloadend = () => resolve(reader.result);
                        reader.readAsDataURL(blob);
                    });
                    
                    const imgDimensions = await new Promise((resolve) => {
                        const tempImg = new Image();
                        tempImg.onload = () => resolve({ w: tempImg.naturalWidth, h: tempImg.naturalHeight });
                        tempImg.onerror = () => resolve({ w: 1, h: 1 });
                        tempImg.src = img.src;
                    });
                    
                    const imgRatio = imgDimensions.w / imgDimensions.h;
                    const objFit = img.style.objectFit || 'cover';
                    
                    let finalW, finalH, finalX, finalY;
                    
                    if (isSlide1) {
                        // Full bleed
                        finalX = mediaX;
                        finalY = 0;
                        finalW = mediaW;
                        finalH = mediaH;
                    } else {
                        // Always maintain aspect ratio - no deformation
                        const boxRatio = mediaW / mediaH;
                        
                        if (objFit === 'contain' || imgRatio > 2 || imgRatio < 0.5) {
                            // Contain mode or extreme aspect ratios
                            if (imgRatio > boxRatio) {
                                finalW = mediaW;
                                finalH = mediaW / imgRatio;
                            } else {
                                finalH = mediaH;
                                finalW = mediaH * imgRatio;
                            }
                        } else {
                            // Cover mode - still maintain ratio but fill more
                            if (imgRatio > boxRatio) {
                                finalH = mediaH;
                                finalW = mediaH * imgRatio;
                                if (finalW > mediaW * 1.3) {
                                    finalW = mediaW;
                                    finalH = mediaW / imgRatio;
                                }
                            } else {
                                finalW = mediaW;
                                finalH = mediaW / imgRatio;
                                if (finalH > mediaH * 1.3) {
                                    finalH = mediaH;
                                    finalW = mediaH * imgRatio;
                                }
                            }
                        }
                        
                        // Center in media area
                        finalX = mediaX + (mediaW - finalW) / 2;
                        finalY = PADDING_Y + (mediaH - finalH) / 2;
                    }
                    
                    s.addImage({
                        data: base64,
                        x: finalX,
                        y: finalY,
                        w: finalW,
                        h: finalH
                    });
                } catch (imgErr) {
                    console.warn('Could not add image:', imgErr);
                }
            }
        }

        await pptx.writeFile({ fileName: 'laminar-slides.pptx' });
        if (btn) btn.textContent = 'Exportar a PPTX';
        alert('PPTX exportado correctamente!');
    } catch (err) {
        console.error('Error exporting PPTX:', err);
        alert('Error al exportar: ' + err.message);
        const btn = document.querySelector('button[onclick="exportPPTX()"]');
        if (btn) btn.textContent = 'Exportar a PPTX';
    }
}

window.exportPPTX = exportPPTX;
window.next = next;
window.prev = prev;
