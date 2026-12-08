// static/js/planner.js
// Haftalık Otomatik Planlama Algoritması

function getShiftTimes(shiftType) {
    switch(shiftType) {
        case '1': return ['08:00-16:00'];
        case '2': return ['08:00-16:00', '16:00-24:00'];
        case '3': return ['08:00-16:00', '16:00-24:00', '24:00-08:00'];
        case 'm': return ['08:00-20:00', '20:00-08:00'];
        default: return ['08:00-16:00'];
    }
}

function getShiftForVardiya(vardiya, shiftType) {
    const shifts = getShiftTimes(shiftType);
    const lowerVardiya = (vardiya || 'A').toLowerCase();
    
    if (lowerVardiya === 'a') return shifts[0];
    if (lowerVardiya === 'b') return shifts[1] || shifts[0];
    if (lowerVardiya === 'c') return shifts[2] || shifts[0];
    return shifts[0];
}

// =====================================================================
// ÖZEL KURAL: 8 parçalı, baz=3, kalan=1 → "açıkta kalan döküm" kontrolü
// Bu kodlar birincil (anaKod) olarak atanamaz.
// Bir sonraki kodun hazırlama vardiyasına 2. kod olarak eklenir.
// (isHangingCode fonksiyonu dosyanın ilerleyen kısımlarında tanımlanmıştır)
// =====================================================================

function generateWeeklyPlan() {
    // 1. Get selected personnel and their machine assignments
    const selectedPersonnel = [];
    $('.personnel-check:checked').each(function() {
        let pid = parseInt($(this).val());
        let p = allPersonnel.find(x => x.id === pid);
        let mSelect = $(`.personnel-machine-select[data-pid="${pid}"]`).val();
        if(p && mSelect) {
            selectedPersonnel.push({
                ...p,
                machine_id: parseInt(mSelect)
            });
        }
    });

    if(selectedPersonnel.length === 0) {
        Swal.fire('Hata', 'Lütfen en az bir personel ve istasyon seçin', 'warning');
        return;
    }

    if(readyCodes.length === 0) {
        Swal.fire('Hata', 'Planlanacak Hazır üretim kodu bulunamadı', 'warning');
        return;
    }

    const selectedShiftConfig = $('#shiftConfig').val();
    const shifts = getShiftTimes(selectedShiftConfig);
    const MIN_PIECES = 20;
    const MAX_PIECES = 24;      // Hedef üretim
    const TOLERANCE_PIECES = 32; // Toleranslı maksimum (tam döküm sığıyorsa buraya kadar izin ver)

    // Days setup (next 6 days starting today)
    const weekDays = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi"];
    const days = [];
    for(let i=0; i<6; i++) {
        let d = new Date();
        d.setDate(d.getDate() + i);
        days.push({ name: weekDays[i], date: d.toISOString().split('T')[0], isMonday: i===0 });
    }

    // Group personnel by machine_id
    const stationGroups = {};
    selectedPersonnel.forEach(p => {
        if(!stationGroups[p.machine_id]) stationGroups[p.machine_id] = [];
        stationGroups[p.machine_id].push(p);
    });

    // Sort codes by priority (sarkan first, then priority)
    const sortedCodes = [...readyCodes].sort((a, b) => {
        let aSarkan = (a.veri === 'sarkan') ? 1 : 0;
        let bSarkan = (b.veri === 'sarkan') ? 1 : 0;
        if(bSarkan !== aSarkan) return bSarkan - aSarkan;
        return a.priority - b.priority;
    });

    const globalCodeRemaining = {};
    sortedCodes.forEach(code => {
        globalCodeRemaining[code.id] = code.required_quantity;
    });

    const globalCodeAssignments = {}; 
    const activeCodeStations = {}; 
    const sarkanCodeTracker = {}; 
    const sarkanCodesOnlyMonday = {}; 

    let stationIds = Object.keys(stationGroups);
    let stationIndex = 0;
    sortedCodes.forEach(code => {
        if (code.veri === 'sarkan') { 
            let assignedStation = stationIds[stationIndex % stationIds.length];
            sarkanCodeTracker[code.id] = assignedStation;
            sarkanCodesOnlyMonday[code.id] = true; 
            stationIndex++;
        }
    });

    const planDataFinal = []; 
    const plan = {}; 
    
    days.forEach(day => {
        plan[day.name] = {};
        shifts.forEach(shift => { plan[day.name][shift] = []; });
    });

    for (let dayIndex = 0; dayIndex < days.length; dayIndex++) {
        const day = days[dayIndex];
        
        shifts.forEach(shiftTime => {
            stationIds.forEach(station_id => {
                const stationPersonnel = stationGroups[station_id];
                const shiftPersonnel = stationPersonnel.filter(p => {
                    return getShiftForVardiya(p.default_shift, selectedShiftConfig) === shiftTime;
                });
                
                shiftPersonnel.forEach(person => {
                    let totalPiecesForShift = 0;
                    const assignments = [];
                    
                    let assignedCodeId = getNextCodeForStation(
                        station_id, Object.keys(stationGroups), globalCodeAssignments,
                        globalCodeRemaining, sortedCodes, day.isMonday, shiftTime,
                        shifts[0], sarkanCodeTracker, activeCodeStations
                    );
                    
                    if (assignedCodeId && globalCodeRemaining[assignedCodeId] > 0) {
                        const currentCode = sortedCodes.find(c => c.id === assignedCodeId);
                        
                        let baz = currentCode.baz || 1;
                        if (selectedShiftConfig === 'm') baz = Math.ceil(baz * 1.5);
                        
                        const hasCodeChange = checkCodeChangeInCurrentShift(person.id, day.name, shiftTime, plan, assignedCodeId);
                        if (hasCodeChange) baz = Math.max(1, baz - 1);
                        const piecesPerUnit = currentCode.piece_count || 1;
                        let toProduce = Math.min(baz, globalCodeRemaining[assignedCodeId]);
                        
                        // KURAL:
                        // Parça adedi 7 veya 8 → tolerans uygulanır, toplam 32'ye kadar izin ver
                        // Parça adedi 7'nin altı → tolerans yok, toplam max 24 (değişiklik yok)
                        let totalPieces = toProduce * piecesPerUnit;
                        
                        if (piecesPerUnit === 7 || piecesPerUnit === 8) {
                            // Toleranslı mod: 32'ye kadar izin ver
                            const toleranceCastings = Math.floor(TOLERANCE_PIECES / piecesPerUnit);
                            if (toleranceCastings > toProduce) {
                                toProduce = Math.min(toleranceCastings, globalCodeRemaining[assignedCodeId]);
                            }
                            totalPieces = toProduce * piecesPerUnit;
                            // Güvenlik: 32'yi asla geçme
                            if (totalPieces > TOLERANCE_PIECES) {
                                toProduce = Math.floor(TOLERANCE_PIECES / piecesPerUnit);
                                if (toProduce === 0) toProduce = 1;
                                totalPieces = toProduce * piecesPerUnit;
                            }
                        } else {
                            // Normal mod: max 24 parça
                            if (totalPieces > MAX_PIECES) {
                                toProduce = Math.floor(MAX_PIECES / piecesPerUnit);
                                if (toProduce === 0) toProduce = 1;
                                totalPieces = toProduce * piecesPerUnit;
                            }
                        }
                        
                        if (toProduce > 0) {
                            assignments.push({
                                personel_id: person.id,
                                code_id: assignedCodeId,
                                machine_id: parseInt(station_id),
                                adet: toProduce,
                                kod_degisimi: hasCodeChange
                            });
                            globalCodeRemaining[assignedCodeId] -= toProduce;
                            totalPiecesForShift += (toProduce * piecesPerUnit);
                            
                            if (globalCodeRemaining[assignedCodeId] === 0) {
                                delete activeCodeStations[assignedCodeId];
                            }
                            
                            // İkinci kod yalnızca 24 hedefine ulaşmak için devreye girer (tolerans sadece 1. koda uygulanır)
                            const needsMore = totalPiecesForShift < MAX_PIECES;
                            if (globalCodeRemaining[assignedCodeId] === 0 && needsMore) {
                                let secondCodeId = getNextCodeForStation(
                                    station_id, Object.keys(stationGroups), globalCodeAssignments,
                                    globalCodeRemaining, sortedCodes, day.isMonday, shiftTime,
                                    shifts[0], sarkanCodeTracker, activeCodeStations
                                );
                                
                                if (secondCodeId) {
                                    const sc = sortedCodes.find(c => c.id === secondCodeId);
                                    if(currentCode.veri === 'sarkan' && sc.veri === 'sarkan') {
                                        secondCodeId = findNormalCodeForStation(station_id, globalCodeAssignments, globalCodeRemaining, sortedCodes, day.isMonday, activeCodeStations);
                                    }
                                }
                                
                                if (secondCodeId && globalCodeRemaining[secondCodeId] > 0) {
                                    const updatedSecond = sortedCodes.find(c => c.id === secondCodeId);
                                    let secondBaz = updatedSecond.baz || 1;
                                    if(selectedShiftConfig === 'm') secondBaz = Math.ceil(secondBaz * 1.5);
                                    
                                    const tempSecondBaz = Math.max(1, secondBaz - 1);
                                    let firstBaz = currentCode.baz || 1;
                                    if(selectedShiftConfig === 'm') firstBaz = Math.ceil(firstBaz * 1.5);
                                    
                                    const ratio = assignments[0].adet / firstBaz;
                                    const remCap = Math.ceil(tempSecondBaz * (1 - ratio));
                                    const sPieces = updatedSecond.piece_count || 1;
                                    
                                    // PREPARATION PENALTY: 1 casting of the new piece
                                    const penaltyPieces = sPieces; 
                                    // İkinci kod için hedef MAX_PIECES (24) - tolerans uygulanmaz
                                    const availablePieces = MAX_PIECES - totalPiecesForShift;
                                    let capacityAfterPenalty = availablePieces - penaltyPieces;
                                    let secondProd = Math.min(remCap, globalCodeRemaining[secondCodeId]);
                                    if ((secondProd * sPieces) > capacityAfterPenalty) {
                                        secondProd = Math.floor(capacityAfterPenalty / sPieces);
                                    }
                                    secondProd = Math.max(0, secondProd);
                                    
                                    if(secondProd >= 0) {
                                        assignments.push({
                                            personel_id: person.id,
                                            code_id: secondCodeId,
                                            machine_id: parseInt(station_id),
                                            adet: secondProd,
                                            kod_degisimi: true
                                        });
                                        globalCodeRemaining[secondCodeId] -= secondProd;
                                        totalPiecesForShift += penaltyPieces + (secondProd * sPieces);
                                        
                                        if(!globalCodeAssignments[secondCodeId]) globalCodeAssignments[secondCodeId] = station_id;
                                        activeCodeStations[secondCodeId] = person.id;
                                        
                                        if (globalCodeRemaining[secondCodeId] === 0) {
                                            delete activeCodeStations[secondCodeId];
                                        }
                                    }
                                }
                            }
                            
                            // =====================================================================
                            // ÖZEL KURAL: 8 parçalı, baz=3, kalan=1 açık döküm varsa,
                            // bu kodu bir sonraki kodun hazırlama süreciyle birlikte ver.
                            // Yani bu açık döküm, 2. kod pozisyonunda (hazırlama cezasıyla) verilir.
                            // Sadece hâlâ kapasite varsa eklenir.
                            // =====================================================================
                            if (totalPiecesForShift < MAX_PIECES) {
                                let hangingCodeId = findHangingCode(
                                    station_id, globalCodeAssignments, globalCodeRemaining,
                                    sortedCodes, activeCodeStations
                                );
                                if (hangingCodeId && globalCodeRemaining[hangingCodeId] > 0) {
                                    const hCode = sortedCodes.find(c => c.id === hangingCodeId);
                                    const hPieces = hCode.piece_count || 1;
                                    const availableForHanging = MAX_PIECES - totalPiecesForShift;
                                    // Hazırlama cezası: 1 hazırlık dökümü + 1 üretim dökümü (kalan=1)
                                    const hangingPenalty = hPieces; // hazırlık parçası
                                    const hangingProd = 1;           // kalan=1 döküm
                                    const hangingTotal = hangingPenalty + (hangingProd * hPieces);
                                    if (availableForHanging >= hangingTotal) {
                                        assignments.push({
                                            personel_id: person.id,
                                            code_id: hangingCodeId,
                                            machine_id: parseInt(station_id),
                                            adet: hangingProd,
                                            kod_degisimi: true
                                        });
                                        globalCodeRemaining[hangingCodeId] -= hangingProd;
                                        totalPiecesForShift += hangingTotal;
                                        
                                        if (!globalCodeAssignments[hangingCodeId]) globalCodeAssignments[hangingCodeId] = station_id;
                                        activeCodeStations[hangingCodeId] = person.id;
                                        
                                        if (globalCodeRemaining[hangingCodeId] === 0) {
                                            delete activeCodeStations[hangingCodeId];
                                        }
                                    }
                                }
                            }
                        }
                    }
                    
                    assignments.forEach(a => {
                        plan[day.name][shiftTime].push(a);
                        planDataFinal.push({
                            production_code_id: a.code_id,
                            personnel_id: a.personel_id,
                            machine_id: parseInt(station_id),
                            date: day.date,
                            shift: shiftTime,
                            planned_quantity: a.adet
                        });
                    });
                });
            });
        });
    }

    window.currentPlanDataFinal = planDataFinal;
    if(planDataFinal.length === 0) {
        Swal.fire('Bilgi', 'Atanacak görev bulunamadı.', 'info');
        return;
    }
    displayProductionPlan(plan);
}

function displayProductionPlan(planObj) {
    const container = document.getElementById('bentoGridContent');
    container.innerHTML = '';
    
    $('#saveBentoPlanBtn').off('click').on('click', function() {
        let options = {};
        for(let i=1; i<=52; i++) options[i] = i + ". Hafta";
        Swal.fire({
            title: 'Hafta Seçimi',
            input: 'select',
            inputOptions: options,
            inputPlaceholder: 'Hafta Seçiniz',
            showCancelButton: true,
            confirmButtonText: '<i class="fas fa-save me-1"></i> Kaydet',
            cancelButtonText: 'İptal',
            inputValidator: (value) => {
                if(!value) return 'Hafta numarası zorunludur!';
            }
        }).then((result) => {
            if(result.isConfirmed && result.value) {
                postBulkPlan(parseInt(result.value), window.currentPlanDataFinal);
            }
        });
    });
    
    Object.keys(planObj).forEach(day => {
        let bentoHTML = `
            <div class="day-bento mb-4">
                <div class="day-header">
                    <div class="day-title"><i class="far fa-calendar-alt me-2"></i>${day}</div>
                </div>
                <div class="shift-sections">
        `;
        
        Object.keys(planObj[day]).forEach(shift => {
            bentoHTML += `
                <div class="shift-section">
                    <div class="shift-title"><i class="far fa-clock me-2"></i>${shift}</div>
                    <table class="production-table">
                        <thead>
                            <tr>
                                <th>Kod</th>
                                <th>Kişi</th>
                                <th>Tezgah</th>
                                <th>Döküm Adedi</th>
                                <th>Parça Adedi</th>
                                <th>Toplam Adet</th>
                            </tr>
                        </thead>
                        <tbody>
            `;
            
            let assignments = planObj[day][shift];
            if(assignments.length === 0) {
                bentoHTML += `<tr><td colspan="6" class="text-center text-muted">Planlanmış iş yok</td></tr>`;
            } else {
                assignments.forEach(a => {
                    let c = readyCodes.find(x => x.id === a.code_id);
                    let p = allPersonnel.find(x => x.id === a.personel_id);
                    let m = allMachines.find(x => x.id === parseInt(a.machine_id));
                    let rowClass = (c && c.veri === 'sarkan') ? 'sarkan-row' : '';
                    let cCode = c ? c.code : '-';
                    let pCount = c ? (c.piece_count || 1) : 1;
                    let totalPieces = a.adet * pCount;
                    if (a.kod_degisimi) totalPieces += pCount;
                    
                    let hazirlikInfo = a.kod_degisimi ? `<br><small class="text-warning fw-bold mt-1 d-inline-block" style="font-size:0.75em;"><i class="fas fa-tools"></i> Hazırlık: ${pCount} Parça</small>` : '';
                    
                    bentoHTML += `
                        <tr class="${rowClass}">
                            <td class="code-cell align-middle">${cCode}${hazirlikInfo}</td>
                            <td class="align-middle">${p ? p.name + ' ' + p.surname : '-'}</td>
                            <td class="align-middle"><span class="station-cell">${m ? m.name : '-'}</span></td>
                            <td class="align-middle"><span class="badge bg-primary" style="font-size: 0.9em;">${a.adet}</span></td>
                            <td class="align-middle"><span class="badge bg-secondary" style="font-size: 0.9em;">${pCount}</span></td>
                            <td class="align-middle"><span class="badge bg-success" style="font-size: 0.9em;">${totalPieces}</span></td>
                        </tr>
                    `;
                });
            }
            
            bentoHTML += `
                        </tbody>
                    </table>
                </div>
            `;
        });
        
        bentoHTML += `
                </div>
            </div>
        `;
        container.innerHTML += bentoHTML;
    });
    
    $('#bentoRow').slideDown();
    $('html, body').animate({ scrollTop: $("#bentoRow").offset().top - 50 }, 500);
}

// =====================================================================
// Bir kodun "8 parça, baz=3, kalan=1" (açıkta kalan döküm) olup olmadığını kontrol eder.
// Bu kodlar birincil kod olarak atanamaz; bir sonraki kodun hazırlama vardiyasına eklenir.
// =====================================================================
function isHangingCode(code, remaining) {
    return (code.piece_count === 8 && (code.baz || 1) === 3 && remaining[code.id] === 1);
}

function getNextCodeForStation(station, stationList, globalAssignments, remaining, sortedCodes, isMonday, currentShift, firstShift, sarkanTracker, activeStations) {
    for (const [codeIdStr, s] of Object.entries(globalAssignments)) {
        let cid = parseInt(codeIdStr);
        const code = sortedCodes.find(c => c.id === cid);
        // Açıkta kalan (8 parça, baz=3, kalan=1) kodları birincil olarak atama
        if (code && isHangingCode(code, remaining)) continue;
        if (s == station && remaining[cid] > 0) return cid;
    }
    
    for (const code of sortedCodes) {
        // Açıkta kalan (8 parça, baz=3, kalan=1) kodları birincil olarak atama
        if (isHangingCode(code, remaining)) continue;
        if (remaining[code.id] > 0 && !activeStations[code.id]) {
            if (isMonday && currentShift === firstShift) {
                if (code.veri === 'sarkan') {
                    if (sarkanTracker[code.id] == station) {
                        if (!globalAssignments[code.id]) globalAssignments[code.id] = station;
                        activeStations[code.id] = station;
                        return code.id;
                    }
                } else {
                    if (!globalAssignments[code.id]) globalAssignments[code.id] = station;
                    activeStations[code.id] = station;
                    return code.id;
                }
            } else if (isMonday && code.veri === 'sarkan') {
                continue; 
            } else {
                if (!globalAssignments[code.id] || globalAssignments[code.id] == station) {
                    if (!globalAssignments[code.id]) globalAssignments[code.id] = station;
                    activeStations[code.id] = station;
                    return code.id;
                }
            }
        }
    }
    return null;
}

// Açıkta kalan (8 parça, baz=3, kalan=1) kodlardan istasyona uygun birini bul
function findHangingCode(station, globalAssignments, remaining, sortedCodes, activeStations) {
    for (const code of sortedCodes) {
        if (!isHangingCode(code, remaining)) continue;
        if (activeStations[code.id]) continue;
        if (!globalAssignments[code.id] || globalAssignments[code.id] == station) {
            if (!globalAssignments[code.id]) globalAssignments[code.id] = station;
            activeStations[code.id] = station;
            return code.id;
        }
    }
    return null;
}

function findNormalCodeForStation(station, globalAssignments, remaining, sortedCodes, isMonday, activeStations) {
    for (const code of sortedCodes) {
        if (code.veri !== 'sarkan' && remaining[code.id] > 0 && !activeStations[code.id]) {
            if (isMonday) {
                if (globalAssignments[code.id] == station || !globalAssignments[code.id]) {
                    if (!globalAssignments[code.id]) globalAssignments[code.id] = station;
                    return code.id;
                }
            } else {
                if (!globalAssignments[code.id] || globalAssignments[code.id] == station) {
                    if (!globalAssignments[code.id]) globalAssignments[code.id] = station;
                    return code.id;
                }
            }
        }
    }
    return null;
}

function checkCodeChangeInCurrentShift(person_id, dayName, shiftTime, plan, currentCodeId) {
    const assignments = plan[dayName][shiftTime] || [];
    const pAssigns = assignments.filter(a => a.personel_id === person_id);
    if (pAssigns.length > 0) {
        let last = pAssigns[pAssigns.length - 1];
        if (last.code_id === currentCodeId) return false;
        return true;
    }
    return false;
}

function postBulkPlan(week_number, planArray) {
    if(!planArray || planArray.length === 0) {
        Swal.fire('Bilgi', 'Atanacak görev bulunamadı.', 'info');
        return;
    }

    Swal.fire({
        title: 'Plan Oluşturuluyor...',
        text: planArray.length + ' adet görev hesaplandı ve sunucuya gönderiliyor.',
        allowOutsideClick: false,
        didOpen: () => Swal.showLoading()
    });

    $.ajax({
        url: "/api/daily_plans/bulk",
        type: "POST",
        contentType: "application/json",
        data: JSON.stringify({ week_number: week_number, plans: planArray }),
        success: function(res) {
            Swal.fire({
                icon: 'success', 
                title: 'Başarılı!', 
                text: res.count + ' görev başarıyla planlandı!',
                timer: 2000, 
                showConfirmButton: false
            }).then(() => {
                loadProductionCodes();
                $('#bentoRow').slideUp();
                $('#bentoGridContent').html('');
            });
        },
        error: function(err) {
            Swal.fire('Hata', 'Plan kaydedilirken bir hata oluştu.', 'error');
        }
    });
}
