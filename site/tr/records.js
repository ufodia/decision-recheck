'use strict';

// Turkish wording for the sentences the local runner writes into the recorded
// example. Quoted source text stays in English because it is the evidence itself.
// An unknown sentence is returned unchanged; tests/test_site_demo.py fails on any gap.
window.recordedExample = (() => {
  const exact = new Map(Object.entries({
    'Read the selected plan': 'Seçilen planı okuma',
    'Attempt CSV export': 'CSV dışa aktarmayı deneme',
    'Find export guidance': 'Dışa aktarma yardımını bulma',
    'Advertising agrees with plan entitlement': 'Reklam, planın sunduğuyla uyuşuyor',
    'Help answer agrees with plan entitlement': 'Yardım yanıtı, planın sunduğuyla uyuşuyor',
    'Stay within $20 per month': 'Ayda 20 $ sınırını aşmamak',
    'CSV export is included in the selected plan': 'Seçilen planda CSV dışa aktarma olması',
    'Export guidance is present': 'Dışa aktarma yardımının bulunması',
    'Readiness for the supplied user requirements': 'Belirtilen kullanıcı gereksinimlerine hazırlık',
    'Supplied promise and document alignment': 'Vaat ile belgelerin uyumu',
    'The supplied requirements and statements agree within the declared scope. Review the task evidence for the behavior actually exercised.':
      'Gereksinimler ve ifadeler belirtilen kapsamda uyuşuyor. Gerçekten denenen davranış için görev kanıtına bakın.',
    'The selected statement and product fields agree for this plan. Any task or buyer gaps are separate from this document comparison.':
      'Bu plan için seçilen ifade ve ürün alanları uyuşuyor. Görevlerdeki ya da alıcı tarafındaki eksikler bu belge karşılaştırmasından ayrıdır.',
    'Use the linked findings to distinguish unmet buyer criteria, task assertion failures, and conflicting statements. Reproduce the material discrepancy on the selected plan before changing the product or its documentation.':
      'Karşılanmayan alıcı ölçütlerini, başarısız görevleri ve çelişen ifadeleri bağlı bulgulardan ayırın. Ürünü ya da belgeleri değiştirmeden önce farkı seçilen planda yeniden üretin.',
    'Some supplied statements conflict with their scoped product references. Verify behavior and the selected plan before correcting the indicated statements.':
      'Bazı ifadeler ürün kayıtlarıyla çelişiyor. Bu ifadeleri düzeltmeden önce davranışı ve seçilen planı doğrulayın.',
    'Review the plan/requirement mismatch. Keep the buyer constraint explicit; a copy change alone cannot resolve it.':
      'Plan ile gereksinim arasındaki uyuşmazlığı inceleyin. Alıcının sınırını açıkça yazın, metni değiştirmek tek başına bunu çözmez.',
    'Reproduce the linked attempt and inspect its recorded steps before changing product or copy. An incomplete attempt does not establish that a feature is absent.':
      'Ürünü ya da metni değiştirmeden önce bağlı denemeyi yeniden üretin ve kayıtlı adımlarına bakın. Yarım kalan bir deneme, özelliğin olmadığını göstermez.',
    'Treat this criterion as unmet for the checked plan. Review a different plan or confirm that the requirement can change.':
      'Bu ölçütü incelenen plan için karşılanmamış sayın. Başka bir plana bakın ya da gereksinimin değişebileceğini doğrulayın.',
    'Fictional fixture: inline data and deterministic task assertions are not live customer or vendor evidence.':
      'Kurgusal örnek: buradaki veriler ve görev sonuçları gerçek bir müşteriden ya da satıcıdan gelmez.',
    'Unaffected pure fixture attempts were reused as historical evidence with their original times. They were not freshly executed.':
      'Etkilenmeyen örnek denemeler, özgün zamanlarıyla geçmiş kanıt olarak yeniden kullanıldı. Yeniden çalıştırılmadı.'
  }));
  const reused = 'Historical pure fixture attempt reused after equivalent dependency checks; not freshly executed. ';
  const names = { True: 'var', False: 'yok' };
  const tests = { passed: 'geçti', failed: 'başarısız' };
  const value = (text) => names[text] || text.replace(/^'(.*)'$/s, '“$1”');
  const patterns = [
    [/^Requirement is not met: (.+)$/s, (_, title) => `Karşılanmayan gereksinim: ${translate(title)}`],
    [/^Declared task assertion did not match: (.+)$/s, (_, title) => `Beklenen görev sonucu çıkmadı: ${translate(title)}`],
    [/^Supplied statement (\S+): (\w+)\. Scoped product reference (\S+): (\w+)\.$/, (_, a, x, b, y) => `İfadede ${a}: ${value(x)}. Ürün kaydında ${b}: ${value(y)}.`],
    [/^Captured (.+) from (\S+)\. Declared comparison: (lte|eq|contains) (.+?)\.(?: Linked task (\S+): (passed|failed)\.)?$/s, (_, seen, field, rule, wanted, task, result) => {
      const expected = { lte: `en çok ${wanted}`, eq: value(wanted), contains: `${value(wanted)} geçmesi` }[rule];
      return `${field} alanında kaydedilen: ${value(seen)}. Beklenen: ${expected}.${task ? ` Bağlı görev ${task}: ${tests[result]}.` : ''}`;
    }],
    [/^Keep the statement within the plan and terms supported by (\S+)\. Verify behavior before making a broader promise\.$/, (_, field) => `İfadeyi ${field} alanının desteklediği plan ve koşullarla sınırlı tutun. Daha geniş bir vaat vermeden önce davranışı doğrulayın.`],
    [/^Verify the scoped behavior against (\S+)\. If confirmed, correct (\S+) for the selected plan and compare it again\.$/, (_, source, target) => `Davranışı ${source} alanıyla doğrulayın. Doğruysa seçilen plan için ${target} alanını düzeltip yeniden karşılaştırın.`],
    [/^Inspect the recorded assertion for (\S+) and verify the route on this plan before relying on it\.$/, (_, task) => `Buna güvenmeden önce ${task} görevinin kaydına bakın ve yolu bu planda doğrulayın.`],
    [/^Deterministic fictional (plan|export|help) assertion: (.+)$/s, (_, kind, seen) => `Kurgusal ${{ plan: 'plan', export: 'dışa aktarma', help: 'yardım' }[kind]} denemesinin kaydı: “${seen.trim()}”`]
  ];
  function translate(text) {
    if (exact.has(text)) return exact.get(text);
    if (text.startsWith(reused)) return `Bağımlılıkları değişmediği için geçmiş deneme yeniden kullanıldı, baştan çalıştırılmadı. ${translate(text.slice(reused.length))}`;
    for (const [pattern, write] of patterns) if (pattern.test(text)) return text.replace(pattern, write);
    return text;
  }
  return translate;
})();
