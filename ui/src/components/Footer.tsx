/**
 * Short notice; the full text is in AboutDialog.
 * Required by bilge-community-1.0 (Part I, sections 1-4) and the Bilge Terms of Use, article 9:
 * "Built with Bilge" with its link, no implied endorsement, and the AI notice to end users.
 */
export function Footer({ onAbout }: { onAbout: () => void }) {
  return (
    <footer className="footer">
      <div className="foot-left">
        <a href="https://samettalhatozlu.github.io/" target="_blank" rel="noopener noreferrer">
          © 2026 Samet Talha Tozlu
        </a>
        <span>Bağımsız bir yazılımdır.</span>
      </div>
      <p className="foot-center">
        Bu asistan bir yapay zekadır; yanıtları hatalı, eksik veya güncelliğini yitirmiş olabilir ve uzman görüşünün yerine geçmez.
        Önemli bilgileri doğrulayın.{" "}
        <button type="button" onClick={onAbout}>
          Kullanım koşulları
        </button>
      </p>
      <div className="foot-right">
        <a href="https://bilge.gov.tr/license" target="_blank" rel="noopener noreferrer">
          Bilge ile geliştirilmiştir
        </a>
        <span>
          TÜBİTAK BİLGEM’in geliştirdiği Bilge-9B-base modelinden türetilmiştir. TÜBİTAK veya TÜBİTAK BİLGEM’in resmi ürünü
          değildir; bu kurumlarca onaylanmamış ve desteklenmemektedir.
        </span>
      </div>
    </footer>
  );
}
