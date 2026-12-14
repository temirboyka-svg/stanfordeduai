def get_course_project_template(group_number, lessons):
    if group_number == 1:
        return {
            'title': 'Mini loyiha: Aqlli kassa cheki',
            'theory': (
                'Loyiha C++ dasturining boshlang‘ich tuzilishi, '
                'o‘zgaruvchilar va ma’lumot kiritish/chiqarishni amalda '
                'birlashtiradi.\n\n'
                'Mahsulot nomi uchun string, dona soni uchun int, narx va '
                'chegirma uchun double turidagi o‘zgaruvchilardan '
                'foydalaning. cin orqali qiymatlarni o‘qing, cout orqali '
                'chekni chiqaring. Oraliq hisob-kitoblarni alohida '
                'o‘zgaruvchilarda saqlang.'
            ),
            'description': (
                'Mini kassa dasturini yarating. Dastur foydalanuvchidan '
                'bitta so‘zli mahsulot nomi, bitta mahsulot narxi, dona '
                'soni va chegirma foizini qabul qilsin.\n\n'
                '1. Jami narx = mahsulot narxi × dona soni.\n'
                '2. Chegirma summasi = jami narx × chegirma foizi / 100.\n'
                '3. To‘lanadigan summa = jami narx − chegirma summasi.\n\n'
                'Mahsulot nomi, dona soni, jami narx, chegirma va yakuniy '
                'summani chek ko‘rinishida chiqaring. Pul qiymatlarini '
                'verguldan keyin ikki xona bilan ko‘rsating.\n\n'
                'Misol: Daftar 12000 3 10. Natija: jami 36000, chegirma '
                '3600, to‘lov 32400.'
            ),
            'solution': (
                '#include <iomanip>\n'
                '#include <iostream>\n'
                '#include <string>\n\n'
                'using namespace std;\n\n'
                'int main() {\n'
                '    string product_name;\n'
                '    double price;\n'
                '    int quantity;\n'
                '    double discount_percent;\n\n'
                '    cin >> product_name >> price >> quantity '
                '>> discount_percent;\n\n'
                '    double subtotal = price * quantity;\n'
                '    double discount = subtotal * discount_percent / 100.0;\n'
                '    double total = subtotal - discount;\n\n'
                '    cout << fixed << setprecision(2);\n'
                '    cout << "Mahsulot: " << product_name << "\\n";\n'
                '    cout << "Dona: " << quantity << "\\n";\n'
                '    cout << "Jami: " << subtotal << "\\n";\n'
                '    cout << "Chegirma: " << discount << "\\n";\n'
                '    cout << "To‘lov: " << total << "\\n";\n'
                '    return 0;\n'
                '}'
            ),
        }

    if group_number == 2:
        return {
            'title': 'Mini loyiha: Tanlovga qabulni tekshirish',
            'theory': (
                'Loyiha taqqoslash operatorlari, if/else shartlari va '
                'mantiqiy AND (&&) operatorini qo‘llaydi. && ifodasida '
                'barcha shartlar rost bo‘lsagina umumiy natija rost '
                'bo‘ladi.\n\n'
                'Masalan, tanlovga kirish uchun test bali ham, davomat '
                'ham belgilangan chegaradan yuqori bo‘lishi kerak.'
            ),
            'description': (
                'Tanlovga qabul qilinishini aniqlaydigan dastur yozing. '
                'Foydalanuvchidan test bali (0–100), davomat foizi '
                '(0–100) va ota-ona roziligini (1 — bor, 0 — yo‘q) oling.\n\n'
                'Nomzod faqat test bali kamida 70, davomat kamida 80% va '
                'rozilik mavjud bo‘lsa qabul qilinsin. Shartlarning '
                'barchasini && bilan tekshiring. Natijada “Qabul qilindi” '
                'yoki “Qabul qilinmadi” deb chiqaring.\n\n'
                'Misol: 85 90 1 → Qabul qilindi; 75 78 1 → Qabul qilinmadi.'
            ),
            'solution': (
                '#include <iostream>\n'
                'using namespace std;\n\n'
                'int main() {\n'
                '    int test_score;\n'
                '    int attendance;\n'
                '    int has_parent_consent;\n'
                '    cin >> test_score >> attendance >> has_parent_consent;\n\n'
                '    if (test_score >= 70 && attendance >= 80 && '
                'has_parent_consent == 1) {\n'
                '        cout << "Qabul qilindi";\n'
                '    } else {\n'
                '        cout << "Qabul qilinmadi";\n'
                '    }\n'
                '    return 0;\n'
                '}'
            ),
        }

    lesson_titles = ', '.join(lesson.title for lesson in lessons)
    last_title = lessons[-1].title if lessons else 'kurs mavzulari'
    return {
        'title': f'Mini loyiha: {last_title}',
        'theory': (
            f'Ushbu loyiha quyidagi darslarda o‘tilgan tushunchalarni '
            f'birlashtiradi: {lesson_titles}.'
        ),
        'description': (
            f'{lesson_titles} mavzularidan foydalanib, foydalanuvchi '
            'uchun tushunarli natija beradigan C++ konsol dasturini '
            'yarating. Darslarda o‘tilgan operator va ma’lumot turlarini '
            'qo‘llang, kiritiladigan qiymatlarni aniq so‘rang va natijani '
            'tartibli chiqaring. O‘qituvchi misol kirish va kutilgan '
            'natijalarni guruh mavzulariga moslab tahrirlashi mumkin.'
        ),
        'solution': (
            '#include <iostream>\n'
            'using namespace std;\n\n'
            'int main() {\n'
            '    // Yechimni ushbu guruhda o‘tilgan mavzularga moslang.\n'
            '    return 0;\n'
            '}'
        ),
    }
