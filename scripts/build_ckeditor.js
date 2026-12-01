const fs = require('fs');
const path = require('path');

const sourceDirectory = path.join(
    __dirname,
    '..',
    'node_modules',
    'ckeditor5',
    'dist',
    'browser'
);
const targetDirectory = path.join(
    __dirname,
    '..',
    'main',
    'static',
    'vendor',
    'ckeditor5'
);

fs.mkdirSync(targetDirectory, {recursive: true});
fs.copyFileSync(
    path.join(sourceDirectory, 'ckeditor5.umd.js'),
    path.join(targetDirectory, 'ckeditor5.umd.js')
);
fs.copyFileSync(
    path.join(sourceDirectory, 'ckeditor5.css'),
    path.join(targetDirectory, 'ckeditor5.css')
);
fs.copyFileSync(
    path.join(__dirname, '..', 'node_modules', 'ckeditor5', 'COPYING.GPL'),
    path.join(targetDirectory, 'COPYING.GPL')
);
