import React from 'react';
import concusioQrCode from '../assets/concusio_qrcode.png';
import { PageHeader } from './ui';

const REFERRAL_URL = 'https://www.concusio.co.za';

function ConcussionReferral() {
  return (
    <div>
      <PageHeader
        overline="Concussion support"
        title="Concussion referral"
        subtitle="Use the specialist referral resource for concussion support and assessment."
      />
      <section className="card flex flex-col items-center gap-6 text-center sm:flex-row sm:items-start sm:text-left">
        <div className="rounded-xl bg-white p-4">
          <img
            src={concusioQrCode}
            alt="Scan the Concusio QR code to access the concussion referral website"
            width="192"
            height="192"
            className="h-48 w-48 object-contain"
          />
        </div>
        <div className="max-w-xl">
          <h2 className="text-xl font-semibold text-gray-900 dark:text-white">Visit Concusio</h2>
          <p className="mt-2 text-sm leading-6 text-gray-600 dark:text-gray-300">
            Scan the QR code or open the link below to access the concussion referral resource.
          </p>
          <a
            href={REFERRAL_URL}
            target="_blank"
            rel="noreferrer"
            className="btn-primary mt-5 inline-flex"
          >
            Open concusio.co.za ↗
          </a>
        </div>
      </section>
    </div>
  );
}

export default ConcussionReferral;
